from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APIClient

User = get_user_model()


class MessengerFullIntegrationTest(TestCase):
    def setUp(self):
        self.alice = User.objects.create_user(
            username="alice.ku",
            email="alice@ku.ac.ug",
            password="StrongPassword123!",
            first_name="Alice",
            last_name="Nakalema",
            email_verified=True,
        )
        self.bob = User.objects.create_user(
            username="bob.ku",
            email="bob@ku.ac.ug",
            password="StrongPassword123!",
            first_name="Bob",
            last_name="Okello",
            email_verified=True,
        )
        self.client = APIClient()
        from apps.chatbot.models import AISettings

        AISettings.objects.update_or_create(pk=1, defaults={"provider": "fallback", "enabled": True})

    def test_unauthenticated_has_no_threads(self):
        resp = self.client.get("/api/v1/messages/threads/")
        self.assertIn(resp.status_code, (401, 403))

    def test_full_messenger_workflow(self):
        self.client.force_authenticate(user=self.alice)

        # 1. Directory shows registered user Bob
        dir_resp = self.client.get("/api/v1/auth/directory/?q=bob")
        self.assertEqual(dir_resp.status_code, 200)
        self.assertEqual(len(dir_resp.json()["data"]), 1)

        # 2. Start direct chat
        start_resp = self.client.post(
            "/api/v1/messages/start/",
            {"recipient_username": "bob.ku", "message": "Hey Bob, ready for Physics?"},
            format="json",
        )
        self.assertEqual(start_resp.status_code, 201)
        thread_id = start_resp.json()["data"]["thread_id"]
        msg_id = start_resp.json()["data"]["message"]["id"]

        # 3. Star message
        star_resp = self.client.post(f"/api/v1/messages/messages/{msg_id}/star/")
        self.assertEqual(star_resp.status_code, 200)
        self.assertTrue(star_resp.json()["data"]["is_starred"])

        # 4. Send Poll & Vote
        poll_resp = self.client.post(
            f"/api/v1/messages/threads/{thread_id}/send/",
            {
                "body": "When should we meet?",
                "message_type": "POLL",
                "metadata": {
                    "question": "Study time?",
                    "options": [{"label": "4 PM", "voters": []}, {"label": "6 PM", "voters": []}],
                },
            },
            format="json",
        )
        self.assertEqual(poll_resp.status_code, 201)
        poll_id = poll_resp.json()["data"]["message"]["id"]

        vote_resp = self.client.post(f"/api/v1/messages/messages/{poll_id}/vote/", {"option_index": 0}, format="json")
        self.assertEqual(vote_resp.status_code, 200)
        self.assertIn("alice.ku", vote_resp.json()["data"]["metadata"]["options"][0]["voters"])

        # 5. Upload Attachment
        file_obj = SimpleUploadedFile("notes.txt", b"Physics formula E=mc2", content_type="text/plain")
        att_resp = self.client.post(
            f"/api/v1/messages/threads/{thread_id}/send/",
            {"body": "Formula sheet", "attachment": file_obj},
            format="multipart",
        )
        self.assertEqual(att_resp.status_code, 201)
        self.assertEqual(att_resp.json()["data"]["message"]["message_type"], "FILE")

        # 6. Thread preferences (Mute, Pin, Archive)
        pref_resp = self.client.post(
            f"/api/v1/messages/threads/{thread_id}/preferences/",
            {"is_muted": True, "is_pinned": True, "tts_speed": 1.25},
            format="json",
        )
        self.assertEqual(pref_resp.status_code, 200)
        self.assertTrue(pref_resp.json()["data"]["is_pinned"])

        # 7. Global Search
        search_resp = self.client.get("/api/v1/messages/search/?q=Physics")
        self.assertEqual(search_resp.status_code, 200)
        self.assertGreaterEqual(len(search_resp.json()["data"]), 1)

        # 8. Block & Unblock
        blk_resp = self.client.post("/api/v1/auth/block/", {"username": "bob.ku"}, format="json")
        self.assertEqual(blk_resp.status_code, 200)
        unblk_resp = self.client.post("/api/v1/auth/unblock/", {"username": "bob.ku"}, format="json")
        self.assertEqual(unblk_resp.status_code, 200)

        # 9. Delete Thread
        del_resp = self.client.delete(f"/api/v1/messages/threads/{thread_id}/delete/")
        self.assertEqual(del_resp.status_code, 200)

        # 10. Delete Account confirmation guard + deletion
        bad_del = self.client.post("/api/v1/auth/delete-account/", {"confirm": "NO"}, format="json")
        self.assertEqual(bad_del.status_code, 400)
        ok_del = self.client.post("/api/v1/auth/delete-account/", {"confirm": "DELETE"}, format="json")
        self.assertEqual(ok_del.status_code, 200)
        self.assertFalse(User.objects.filter(username="alice.ku").exists())

    def test_group_invites_marked_contacts_and_username_change(self):
        charlie = User.objects.create_user(
            username="charlie.ku",
            email="charlie@ku.ac.ug",
            password="StrongPassword123!",
            first_name="Charlie",
            last_name="Kato",
            email_verified=True,
        )
        self.client.force_authenticate(user=self.alice)

        # 1. Create group inviting Bob -> Bob must accept before joining participants
        grp_resp = self.client.post(
            "/api/v1/messages/threads/create-group/",
            {"title": "CS Algorithms Circle", "participants": ["bob.ku"]},
            format="json",
        )
        self.assertEqual(grp_resp.status_code, 201)
        grp = grp_resp.json()["data"]
        group_id = grp["id"]
        self.assertEqual(len(grp["participants_list"]), 1)
        self.assertEqual(len(grp["pending_invites"]), 1)
        self.assertEqual(grp["pending_invites"][0]["username"], "bob.ku")

        # 2. Mark thread as is_marked=True
        mark_resp = self.client.post(
            f"/api/v1/messages/threads/{group_id}/preferences/",
            {"is_marked": True},
            format="json",
        )
        self.assertEqual(mark_resp.status_code, 200)
        self.assertTrue(mark_resp.json()["data"]["is_marked"])

        # 3. Invite Charlie via ThreadSettingsView -> creates pending invite
        add_resp = self.client.patch(
            f"/api/v1/messages/threads/{group_id}/settings/",
            {"add_username": "charlie.ku"},
            format="json",
        )
        self.assertEqual(add_resp.status_code, 200)
        self.assertEqual(len(add_resp.json()["data"]["pending_invites"]), 2)

        # 4. Bob lists pending invites & accepts
        self.client.force_authenticate(user=self.bob)
        bob_inv_resp = self.client.get("/api/v1/messages/group-invites/")
        self.assertEqual(bob_inv_resp.status_code, 200)
        self.assertEqual(len(bob_inv_resp.json()["data"]), 1)
        bob_inv_id = bob_inv_resp.json()["data"][0]["id"]

        acc_resp = self.client.post(
            f"/api/v1/messages/group-invites/{bob_inv_id}/respond/",
            {"action": "accept"},
            format="json",
        )
        self.assertEqual(acc_resp.status_code, 200)
        bob_threads = self.client.get("/api/v1/messages/threads/").json()["data"]
        self.assertTrue(any(t["id"] == group_id for t in bob_threads))

        # Bob can now send a message in the group
        msg_resp = self.client.post(
            f"/api/v1/messages/threads/{group_id}/send/",
            {"body": "Glad to join the Algorithms group!"},
            format="json",
        )
        self.assertEqual(msg_resp.status_code, 201)

        # 5. Charlie declines invite -> stays out of participants
        self.client.force_authenticate(user=charlie)
        ch_inv = self.client.get("/api/v1/messages/group-invites/").json()["data"][0]
        dec_resp = self.client.post(
            f"/api/v1/messages/group-invites/{ch_inv['id']}/respond/",
            {"action": "decline"},
            format="json",
        )
        self.assertEqual(dec_resp.status_code, 200)
        ch_threads = self.client.get("/api/v1/messages/threads/").json()["data"]
        self.assertFalse(any(t["id"] == group_id for t in ch_threads))

        # 6. Contacts save, hide, unhide, remove + change username & password
        self.client.force_authenticate(user=self.alice)
        save_c = self.client.post(
            "/api/v1/auth/contacts/save/",
            {"username": "bob.ku", "nickname": "Bobby"},
            format="json",
        )
        self.assertEqual(save_c.status_code, 201)
        hide_c = self.client.post(
            "/api/v1/auth/contacts/hide/",
            {"username": "bob.ku", "is_hidden": True},
            format="json",
        )
        self.assertEqual(hide_c.status_code, 200)
        self.assertTrue(hide_c.json()["data"]["is_hidden"])
        contacts_list = self.client.get("/api/v1/auth/contacts/").json()["data"]
        self.assertEqual(len(contacts_list), 1)
        self.assertEqual(contacts_list[0]["nickname"], "Bobby")
        self.client.post("/api/v1/auth/contacts/remove/", {"username": "bob.ku"}, format="json")
        self.assertEqual(len(self.client.get("/api/v1/auth/contacts/").json()["data"]), 0)

        uname_resp = self.client.post(
            "/api/v1/auth/change-username/",
            {"new_username": "alice.updated"},
            format="json",
        )
        self.assertEqual(uname_resp.status_code, 200)
        self.assertEqual(uname_resp.json()["data"]["user"]["username"], "alice.updated")

        pw_resp = self.client.post(
            "/api/v1/auth/password-change/",
            {
                "current_password": "StrongPassword123!",
                "new_password": "NewStrongPassword456!",
                "new_password_confirm": "NewStrongPassword456!",
            },
            format="json",
        )
        self.assertEqual(pw_resp.status_code, 200)

    def test_system_managed_online_offline_presence(self):
        from datetime import timedelta
        from django.core.cache import cache
        from django.utils import timezone
        from apps.accounts import presence
        from apps.accounts.models import StudentProfile

        cache.clear()
        self.client.force_authenticate(user=self.alice)

        # Bob has not logged in or pinged -> system reports OFFLINE
        dir_resp = self.client.get("/api/v1/auth/directory/?q=bob")
        self.assertEqual(dir_resp.status_code, 200)
        self.assertEqual(dir_resp.json()["data"][0]["availability_status"], "OFFLINE")
        self.assertFalse(dir_resp.json()["data"][0]["is_online"])

        # Alice attempts to manually override availability_status via profile PATCH -> ignored by system
        self.client.post("/api/v1/auth/presence/", {"offline": False}, format="json")
        patch_resp = self.client.patch(
            "/api/v1/auth/profile/",
            {"availability_status": "OFFLINE", "bio": "System presence check"},
            format="json",
        )
        self.assertEqual(patch_resp.status_code, 200)
        self.assertEqual(patch_resp.json()["data"]["bio"], "System presence check")
        self.assertEqual(patch_resp.json()["data"]["availability_status"], "ONLINE")
        self.assertTrue(patch_resp.json()["data"]["is_online"])

        # Heartbeat sets ONLINE; offline beacon sets OFFLINE
        on_resp = self.client.post("/api/v1/auth/presence/", {}, format="json")
        self.assertEqual(on_resp.status_code, 200)
        self.assertEqual(on_resp.json()["data"]["availability_status"], "ONLINE")
        self.assertTrue(on_resp.json()["data"]["is_online"])

        off_resp = self.client.post("/api/v1/auth/presence/", {"offline": True}, format="json")
        self.assertEqual(off_resp.status_code, 200)
        self.assertEqual(off_resp.json()["data"]["availability_status"], "OFFLINE")
        self.assertFalse(off_resp.json()["data"]["is_online"])

        # Stale last_seen (> 90s) with empty cache reports OFFLINE automatically
        presence.mark_online(self.bob, force_db=True)
        self.assertEqual(presence.get_presence_status(self.bob), "ONLINE")
        cache.clear()
        StudentProfile.objects.filter(user=self.bob).update(
            last_seen=timezone.now() - timedelta(minutes=5)
        )
        bob_profile = StudentProfile.objects.get(user=self.bob)
        self.assertEqual(presence.get_presence_status(self.bob, profile=bob_profile), "OFFLINE")

    def test_admin_roles_recycle_bin_onboarding_friends_and_kuenquiryai(self):
        from apps.conversations.models import ChatMessage, ChatSession

        # 1. Multi-step student signup (Kampala University + Computer Science and Information Technology)
        reg1 = self.client.post(
            "/api/v1/auth/register/",
            {
                "first_name": "Grace",
                "last_name": "Nabirye",
                "username": "grace.ku",
                "email": "grace@ku.ac.ug",
                "password": "StrongPassword123!",
                "password_confirm": "StrongPassword123!",
                "registration_type": "STUDENT",
                "education_level": "Undergraduate",
                "university": "Kampala University",
                "department": "Computer Science and Information Technology",
                "year_of_study": 2,
                "skipped_onboarding": False,
            },
            format="json",
        )
        self.assertEqual(reg1.status_code, 201)
        grace = User.objects.get(username="grace.ku")
        grace.email_verified = True
        grace.save()
        self.assertTrue(grace.student_profile.onboarding_completed)

        # 2. Skip signup -> onboarding_completed=False
        reg2 = self.client.post(
            "/api/v1/auth/register/",
            {
                "first_name": "David",
                "last_name": "Ssemwogerere",
                "username": "david.ku",
                "email": "david@ku.ac.ug",
                "password": "StrongPassword123!",
                "password_confirm": "StrongPassword123!",
                "registration_type": "STUDENT",
                "skipped_onboarding": True,
            },
            format="json",
        )
        self.assertEqual(reg2.status_code, 201)
        david = User.objects.get(username="david.ku")
        david.email_verified = True
        david.save()
        self.assertFalse(david.student_profile.onboarding_completed)

        # David completes onboarding with Kampala University + CS & IT -> now matches Grace as Classmate
        self.client.force_authenticate(user=david)
        prof_upd = self.client.patch(
            "/api/v1/auth/profile/",
            {
                "bio": "Hackathon enthusiast",
                "university": "Kampala University",
                "department": "Computer Science and Information Technology",
                "year_of_study": 2,
            },
            format="json",
        )
        self.assertEqual(prof_upd.status_code, 200)
        self.assertTrue(prof_upd.json()["data"]["onboarding_completed"])

        cm_resp = self.client.get("/api/v1/auth/directory/?filter=classmates")
        self.assertEqual(cm_resp.status_code, 200)
        self.assertTrue(any(u["username"] == "grace.ku" for u in cm_resp.json()["data"]))

        # 3. Friends & People You May Know
        pymk = self.client.get("/api/v1/auth/people-you-may-know/")
        self.assertEqual(pymk.status_code, 200)
        self.assertTrue(len(pymk.json()["data"]) >= 1)
        fr_add = self.client.post("/api/v1/auth/friends/add/", {"username": "grace.ku"}, format="json")
        self.assertEqual(fr_add.status_code, 201)
        fr_list = self.client.get("/api/v1/auth/friends/").json()["data"]
        self.assertTrue(any(f["username"] == "grace.ku" for f in fr_list))

        # 4. Group creation with reason="Hackathon" + @kuenquiryai capability response
        grp = self.client.post(
            "/api/v1/messages/threads/create-group/",
            {"title": "KU Hackathon Team", "reason": "Hackathon", "participants": ["grace.ku"]},
            format="json",
        )
        self.assertEqual(grp.status_code, 201)
        gid = grp.json()["data"]["id"]
        self.assertEqual(grp.json()["data"]["reason"], "Hackathon")

        ai_msg = self.client.post(
            f"/api/v1/messages/threads/{gid}/send/",
            {"body": "@kuenquiryai what can you do?"},
            format="json",
        )
        self.assertEqual(ai_msg.status_code, 201)
        self.assertIsNotNone(ai_msg.json()["data"]["ai_reply"])
        self.assertIn("Project & Hackathon Collaboration", ai_msg.json()["data"]["ai_reply"]["body"])

        # Mark thread as favourite
        fav = self.client.post(f"/api/v1/messages/threads/{gid}/preferences/", {"is_favourite": True}, format="json")
        self.assertEqual(fav.status_code, 200)
        self.assertTrue(fav.json()["data"]["is_favourite"])

        # 5. Clear Messenger chat AND delete AI chat session -> both move to Admin Recycle Bin
        self.assertEqual(self.client.delete(f"/api/v1/messages/threads/{gid}/delete/").status_code, 200)
        ai_sess = ChatSession.objects.create(user=david, title="My Web Dev Chat")
        ChatMessage.objects.create(session=ai_sess, sender=ChatMessage.Sender.USER, content="Help with SQL JOIN")
        self.assertEqual(self.client.delete(f"/api/v1/chat/sessions/{ai_sess.public_id}/").status_code, 204)

        # Non-admin denied on admin endpoints
        self.assertEqual(self.client.get("/api/v1/messages/admin/recycle-bin/").status_code, 403)
        self.assertEqual(self.client.get("/api/v1/messages/admin/activity-overview/").status_code, 403)

        # 6. Admin Control Center endpoints
        admin_user = User.objects.create_user(
            username="kuadmin",
            email="admin@ku.ac.ug",
            password="AdminStrongPassword123!",
            role=User.Role.ADMIN,
            email_verified=True,
        )
        self.client.force_authenticate(user=admin_user)

        # Create Department & Quiz
        dept_r = self.client.post(
            "/api/v1/quizzes/admin/departments/",
            {"name": "Software Engineering", "university": "Kampala University"},
            format="json",
        )
        self.assertEqual(dept_r.status_code, 201)

        quiz_r = self.client.post(
            "/api/v1/quizzes/admin/quizzes/",
            {
                "title": "Web Programming Quiz",
                "course_code": "CSC2201",
                "department": "Computer Science and Information Technology",
                "campus": "Ggaba",
                "questions": [
                    {
                        "question_text": "Which tag defines a hyperlink in HTML?",
                        "options": ["<a>", "<link>", "<href>", "<url>"],
                        "correct_index": 0,
                        "explanation": "The <a> anchor tag creates hyperlinks.",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(quiz_r.status_code, 201)

        # Send System Upgrade & System Backup alerts -> visible to David
        up_r = self.client.post(
            "/api/v1/notifications/admin/send/",
            {
                "title": "Upgrade v2.5",
                "message": "System upgrade tonight at 11 PM.",
                "category": "SYSTEM_UPGRADE",
                "target": "all",
            },
            format="json",
        )
        self.assertEqual(up_r.status_code, 201)
        self.assertGreaterEqual(up_r.json()["data"]["sent_count"], 1)

        bk_r = self.client.post(
            "/api/v1/notifications/admin/send/",
            {
                "title": "Backup Alert",
                "message": "Scheduled backup in progress.",
                "category": "SYSTEM_BACKUP",
                "target": "all",
            },
            format="json",
        )
        self.assertEqual(bk_r.status_code, 201)

        # Activity overview & Recycle Bin inspect + restore + purge
        ov = self.client.get("/api/v1/messages/admin/activity-overview/")
        self.assertEqual(ov.status_code, 200)
        self.assertGreaterEqual(ov.json()["data"]["stats"]["recycle_bin_count"], 2)

        rb = self.client.get("/api/v1/messages/admin/recycle-bin/").json()["data"]
        kinds = {i["kind"] for i in rb}
        self.assertIn("messenger", kinds)
        self.assertIn("ai_chat", kinds)

        ai_rec = next(i for i in rb if i["kind"] == "ai_chat")
        det = self.client.get(f"/api/v1/messages/admin/recycle-bin/ai_chat/{ai_rec['item_id']}/")
        self.assertEqual(det.status_code, 200)
        self.assertEqual(len(det.json()["data"]["messages"]), 1)

        rest = self.client.post(f"/api/v1/messages/admin/recycle-bin/ai_chat/{ai_rec['item_id']}/restore/")
        self.assertEqual(rest.status_code, 200)
        ai_sess.refresh_from_db()
        self.assertFalse(ai_sess.is_deleted)

        msg_rec = next(i for i in rb if i["kind"] == "messenger")
        purge = self.client.delete(f"/api/v1/messages/admin/recycle-bin/messenger/{msg_rec['item_id']}/purge/")
        self.assertEqual(purge.status_code, 200)

        # Verify David receives system alerts
        self.client.force_authenticate(user=david)
        alerts = self.client.get("/api/v1/notifications/system-alerts/").json()["data"]
        self.assertTrue(any(a["category"] == "SYSTEM_UPGRADE" for a in alerts))
        self.assertTrue(any(a["category"] == "SYSTEM_BACKUP" for a in alerts))

    def test_register_and_email_verification_grants_dashboard_access(self):
        from urllib.parse import parse_qs, unquote, urlparse
        from django.test import override_settings

        anon = APIClient()
        with override_settings(DEBUG=True, EMAIL_VERIFICATION_REQUIRED=True):
            reg = anon.post(
                "/api/v1/auth/register/",
                {
                    "first_name": "Sarah",
                    "last_name": "Kigozi",
                    "username": "sarah.kigozi",
                    "email": "sarah@ku.ac.ug",
                    "password": "StrongPassword123!",
                    "password_confirm": "StrongPassword123!",
                    "registration_type": "STUDENT",
                    "skipped_onboarding": True,
                },
                format="json",
            )
            self.assertEqual(reg.status_code, 201)
            data = reg.json()["data"]
            self.assertTrue(data["verification_required"])
            self.assertIn("dev_verify_path", data)

            parsed = urlparse(data["dev_verify_path"])
            token = unquote(parse_qs(parsed.query)["token"][0])

            ver = anon.post("/api/v1/auth/verify-email/", {"token": token}, format="json")
            self.assertEqual(ver.status_code, 200)

            sess = anon.get("/api/v1/auth/session/")
            self.assertEqual(sess.status_code, 200)
            self.assertTrue(sess.json()["data"]["authenticated"])
            self.assertTrue(sess.json()["data"]["user"]["email_verified"])

            prof = anon.get("/api/v1/auth/profile/")
            self.assertEqual(prof.status_code, 200)
            self.assertEqual(prof.json()["data"]["email"], "sarah@ku.ac.ug")

    def test_ai_daily_quizzes_campus_typing_password_hash_and_chat_bg(self):
        import io
        from PIL import Image
        from django.contrib.auth.hashers import check_password
        from django.test import override_settings

        # 1. Password hashing & no-store auth headers + KU campus representation
        raw_pw = "SecurePass987!"
        anon = APIClient()
        with override_settings(DEBUG=True, EMAIL_VERIFICATION_REQUIRED=False):
            reg = anon.post(
                "/api/v1/auth/register/",
                {
                    "first_name": "Grace",
                    "last_name": "Namono",
                    "username": "grace.jinja",
                    "email": "grace@ku.ac.ug",
                    "password": raw_pw,
                    "password_confirm": raw_pw,
                    "registration_type": "STUDENT",
                    "university": "Kampala University",
                    "campus": "Jinja",
                    "department": "Computer Science and Information Technology",
                },
                format="json",
            )
            self.assertEqual(reg.status_code, 201)
            self.assertIn("no-store", reg.headers.get("Cache-Control", ""))

            grace = User.objects.get(username="grace.jinja")
            self.assertNotEqual(grace.password, raw_pw)
            self.assertTrue(check_password(raw_pw, grace.password))
            self.assertEqual(grace.student_profile.campus, "Jinja")

            login_resp = anon.post(
                "/api/v1/auth/login/",
                {"identifier": "grace@ku.ac.ug", "password": raw_pw},
                format="json",
            )
            self.assertEqual(login_resp.status_code, 200)
            self.assertIn("no-store", login_resp.headers.get("Cache-Control", ""))
            self.assertNotIn("password", login_resp.json()["data"]["user"])

        # 2. Admin creates Department -> Course -> CourseUnit & generates daily 5-question AI quizzes
        admin = User.objects.create_user(
            username="quiz.admin",
            email="quizadmin@ku.ac.ug",
            password="AdminPassword123!",
            role="ADMIN",
            email_verified=True,
        )
        self.client.force_authenticate(user=admin)
        dept_res = self.client.post(
            "/api/v1/quizzes/admin/departments/",
            {"name": "Software Engineering", "university": "Kampala University"},
            format="json",
        )
        self.assertEqual(dept_res.status_code, 201)
        dept_id = dept_res.json()["data"]["id"]

        pub_depts = anon.get("/api/v1/quizzes/departments/")
        self.assertEqual(pub_depts.status_code, 200)
        self.assertIsInstance(pub_depts.json()["data"], list)

        course_res = self.client.post(
            "/api/v1/quizzes/admin/courses/",
            {"department_id": dept_id, "code": "BSE", "name": "Bachelor of Software Engineering"},
            format="json",
        )
        self.assertEqual(course_res.status_code, 201)
        course_id = course_res.json()["data"]["id"]

        unit_res = self.client.post(
            "/api/v1/quizzes/admin/units/",
            {"course_id": course_id, "code": "SE201", "name": "Python & Database Architecture"},
            format="json",
        )
        self.assertEqual(unit_res.status_code, 201)
        unit_id = unit_res.json()["data"]["id"]

        gen_res = self.client.post(
            "/api/v1/quizzes/admin/generate-daily/",
            {"department_id": dept_id},
            format="json",
        )
        self.assertIn(gen_res.status_code, (200, 201))
        self.assertEqual(gen_res.json()["data"]["created"], 1)

        # Idempotent repeat on same day does not duplicate
        gen_again = self.client.post(
            "/api/v1/quizzes/admin/generate-daily/",
            {"department_id": dept_id},
            format="json",
        )
        self.assertEqual(gen_again.json()["data"]["created"], 0)
        self.assertEqual(gen_again.json()["data"]["existing"], 1)

        # 3. Student fetches daily 5-question quiz, submits intentionally wrong answer, and gets AI explanation
        self.client.force_authenticate(user=grace)
        student_gen = self.client.post(
            "/api/v1/quizzes/daily/generate/",
            {"course_unit_id": unit_id},
            format="json",
        )
        self.assertEqual(student_gen.status_code, 200)
        quiz_data = student_gen.json()["data"]["quiz"]
        self.assertEqual(len(quiz_data["questions"]), 5)

        wrong_answers = {}
        for q in quiz_data["questions"]:
            # Pick index 3 which differs from fallback correct_index 0, or index 1
            wrong_answers[str(q["id"])] = 3

        sub_res = self.client.post(
            f"/api/v1/quizzes/{quiz_data['id']}/submit/",
            {"answers": wrong_answers, "campus": grace.student_profile.campus},
            format="json",
        )
        self.assertEqual(sub_res.status_code, 201)
        sub_data = sub_res.json()["data"]
        self.assertEqual(sub_data["total"], 5)
        self.assertEqual(sub_data["attempt"]["campus"], "Jinja")
        self.assertTrue(len(sub_data["ai_feedback"]) > 0)
        first_item = sub_data["breakdown"][0]
        if not first_item["is_correct"]:
            self.assertIn("Correct Answer:", first_item["explanation"])
            self.assertTrue(first_item["correct_answer"])

        # 4. Admin Quiz Activity Monitor tracks Jinja attempt and counts
        self.client.force_authenticate(user=admin)
        act = self.client.get("/api/v1/quizzes/admin/activity/?campus=Jinja")
        self.assertEqual(act.status_code, 200)
        act_data = act.json()["data"]
        self.assertGreaterEqual(act_data["summary"]["total_attempts"], 1)
        self.assertTrue(any(a["campus"] == "Jinja" and a["username"] == "grace.jinja" for a in act_data["recent_attempts"]))

        # 5. Real-time typing indicator visible across connected users
        self.client.force_authenticate(user=self.alice)
        start_dm = self.client.post(
            "/api/v1/messages/start/",
            {"recipient_username": "grace.jinja", "message": "Hi Grace from Jinja!"},
            format="json",
        )
        self.assertIn(start_dm.status_code, (200, 201))
        tid = start_dm.json()["data"]["thread_id"]

        t_post = self.client.post(f"/api/v1/messages/threads/{tid}/typing/", {"is_typing": True}, format="json")
        self.assertEqual(t_post.status_code, 200)

        self.client.force_authenticate(user=grace)
        t_get = self.client.get(f"/api/v1/messages/threads/{tid}/typing/")
        self.assertEqual(t_get.status_code, 200)
        self.assertTrue(len(t_get.json()["data"]["typing"]) >= 1)

        # 6. Chat typography prefs & custom chat background upload/remove
        pref_r = self.client.patch(
            "/api/v1/auth/profile/",
            {"preferences": {"theme": "dark", "font_size": "large", "font_style": "serif"}},
            format="json",
        )
        self.assertEqual(pref_r.status_code, 200)
        self.assertEqual(pref_r.json()["data"]["preferences"]["font_style"], "serif")

        buf = io.BytesIO()
        Image.new("RGB", (4, 4), (15, 23, 42)).save(buf, format="PNG")
        bg_file = SimpleUploadedFile("wall.png", buf.getvalue(), content_type="image/png")
        bg_up = self.client.post("/api/v1/auth/chat-background/", {"chat_background": bg_file}, format="multipart")
        self.assertEqual(bg_up.status_code, 200)
        self.assertTrue(bg_up.json()["data"]["chat_background_url"])

        bg_del = self.client.delete("/api/v1/auth/chat-background/")
        self.assertEqual(bg_del.status_code, 200)
        self.assertEqual(bg_del.json()["data"]["chat_background_url"], "")

    def test_role_workspaces_ai_fix_proctoring_and_home_slides(self):
        from apps.accounts.models import StudentProfile
        from apps.conversations.models import ChatMessage
        from apps.quizzes.models import Department

        # Create role users
        k_admin = User.objects.create_user(
            username="kadmin1", email="kadmin1@ku.ac.ug", password="Pass1234!", role="KNOWLEDGE_ADMIN", email_verified=True
        )
        lecturer = User.objects.create_user(
            username="lec1", email="lec1@ku.ac.ug", password="Pass1234!", role="LECTURER", email_verified=True
        )
        teacher = User.objects.create_user(
            username="teacher1", email="teacher1@ku.ac.ug", password="Pass1234!", role="TEACHER", email_verified=True
        )
        moderator = User.objects.create_user(
            username="mod1", email="mod1@ku.ac.ug", password="Pass1234!", role="MODERATOR", email_verified=True
        )
        superadmin = User.objects.create_user(
            username="super1", email="super1@ku.ac.ug", password="Pass1234!", role="SUPERADMIN", is_staff=True, is_superuser=True, email_verified=True
        )
        student = self.alice
        StudentProfile.objects.update_or_create(
            user=student,
            defaults={"phone": "+256772123456", "institution_type": "UNIVERSITY", "onboarding_completed": True},
        )
        dept, _ = Department.objects.get_or_create(name="Computing & IT", university="Kampala University")

        # 1. Knowledge Admin: upload RAG doc, archive/restore, generate Q bank & review, @AI config & telemetry
        self.client.force_authenticate(user=k_admin)
        rag_up = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "KU Exam Policy 2026",
                "extracted_text": "Kampala University exams start at 9am. Students must carry valid KU student IDs.",
                "institution_type": "UNIVERSITY",
            },
            format="json",
        )
        self.assertEqual(rag_up.status_code, 201)
        doc_id = rag_up.json()["data"]["id"]

        rag_arch = self.client.delete(f"/api/v1/knowledge/rag-documents/{doc_id}/")
        self.assertEqual(rag_arch.status_code, 200)
        self.assertTrue(rag_arch.json()["data"]["is_archived"])

        rag_unarch = self.client.patch(f"/api/v1/knowledge/rag-documents/{doc_id}/", {"action": "reindex"}, format="json")
        self.assertEqual(rag_unarch.status_code, 200)
        self.assertFalse(rag_unarch.json()["data"]["is_archived"])

        qbank_res = self.client.post(f"/api/v1/knowledge/rag-documents/{doc_id}/generate-quiz-bank/", {}, format="json")
        self.assertEqual(qbank_res.status_code, 201)
        qbank_id = qbank_res.json()["data"]["quiz_id"]

        bank_list = self.client.get("/api/v1/quizzes/knowledge/review-bank/")
        self.assertEqual(bank_list.status_code, 200)
        self.assertTrue(any(q["id"] == qbank_id for q in bank_list.json()["data"]))

        bank_app = self.client.patch(
            f"/api/v1/quizzes/knowledge/review-bank/{qbank_id}/", {"review_status": "APPROVED"}, format="json"
        )
        self.assertEqual(bank_app.status_code, 200)
        self.assertEqual(bank_app.json()["data"]["review_status"], "APPROVED")

        ai_cfg = self.client.patch(
            "/api/v1/chatbot/knowledge/ai-config/",
            {
                "citation_strictness": "STRICT",
                "group_ai_enabled": True,
                "group_ai_auto_reply_rules": [{"keyword": "exam", "reply": "Check KU Exam Policy 2026."}],
            },
            format="json",
        )
        self.assertEqual(ai_cfg.status_code, 200)
        self.assertEqual(ai_cfg.json()["data"]["citation_strictness"], "STRICT")

        telem = self.client.get("/api/v1/chatbot/knowledge/telemetry/")
        self.assertEqual(telem.status_code, 200)
        self.assertIn("rag_sync", telem.json()["data"])

        # 2. Staff (Lecturer & Teacher): Secondary vs University filtering, assigned course isolation,
        # lecture notes, scheduled quiz (withheld results), read-only class channel, Chatbot + Messenger access
        self.client.force_authenticate(user=lecturer)
        lec_course = self.client.post(
            "/api/v1/quizzes/staff/courses/",
            {"department_id": dept.id, "code": "CSC310", "name": "Distributed Systems", "institution_type": "UNIVERSITY"},
            format="json",
        )
        self.assertEqual(lec_course.status_code, 201)
        lec_cid = lec_course.json()["data"]["id"]

        # Lecturer retains full access to Chatbot & Messenger
        lec_chat = self.client.post("/api/v1/chat/message/", {"message": "Explain REST pagination"}, format="json")
        self.assertIn(lec_chat.status_code, (200, 201))
        self.assertIn("assistant_message", lec_chat.json()["data"])
        lec_threads = self.client.get("/api/v1/messages/threads/")
        self.assertEqual(lec_threads.status_code, 200)

        self.client.force_authenticate(user=teacher)
        sec_course = self.client.post(
            "/api/v1/quizzes/staff/courses/",
            {"department_id": dept.id, "code": "S5ICT", "name": "Secondary S5 ICT", "institution_type": "SECONDARY"},
            format="json",
        )
        self.assertEqual(sec_course.status_code, 201)
        sec_only = self.client.get("/api/v1/quizzes/staff/courses/?institution_type=SECONDARY")
        self.assertEqual(sec_only.status_code, 200)
        self.assertTrue(all(c["institution_type"] == "SECONDARY" for c in sec_only.json()["data"]))
        # Teacher cannot access Lecturer's unassigned course roster
        forbidden_roster = self.client.get(f"/api/v1/quizzes/staff/courses/{lec_cid}/roster/")
        self.assertEqual(forbidden_roster.status_code, 403)

        self.client.force_authenticate(user=lecturer)
        enr = self.client.post(f"/api/v1/quizzes/staff/courses/{lec_cid}/roster/", {"username": student.username}, format="json")
        self.assertEqual(enr.status_code, 201)

        note_res = self.client.post(
            f"/api/v1/quizzes/staff/courses/{lec_cid}/notes/",
            {"title": "Week 1 Consensus Notes", "content": "Raft consensus elects a single leader."},
            format="json",
        )
        self.assertEqual(note_res.status_code, 201)

        staff_quiz = self.client.post(
            "/api/v1/quizzes/staff/quizzes/",
            {
                "course_id": lec_cid,
                "title": "CSC310 Midterm Quiz",
                "results_released": False,
                "questions": [
                    {
                        "question_text": "What does CAP stand for?",
                        "options": ["Consistency Availability Partition tolerance", "Cache API Port", "None", "CPU Access Path"],
                        "correct_index": 0,
                        "explanation": "Brewer's CAP theorem.",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(staff_quiz.status_code, 201)
        sq_id = staff_quiz.json()["data"]["id"]
        sq_qid = staff_quiz.json()["data"]["questions"][0]["id"]

        chan_res = self.client.post(
            "/api/v1/messages/staff/class-channels/",
            {"title": "CSC310 Announcements", "course_id": lec_cid, "is_readonly_announcements": True},
            format="json",
        )
        self.assertEqual(chan_res.status_code, 201)
        chan_id = chan_res.json()["data"]["thread"]["id"]

        # Lecturer can post in read-only class channel; enrolled student gets 403
        lec_post = self.client.post(f"/api/v1/messages/threads/{chan_id}/send/", {"body": "Midterm next Friday"}, format="json")
        self.assertEqual(lec_post.status_code, 201)
        self.client.force_authenticate(user=student)
        stu_post = self.client.post(f"/api/v1/messages/threads/{chan_id}/send/", {"body": "Can I reply here?"}, format="json")
        self.assertEqual(stu_post.status_code, 403)

        # Group contact privacy: student phone is masked in group thread participants_list
        grp = self.client.post("/api/v1/messages/threads/create-group/", {"title": "Masked Phone Study Group"}, format="json")
        self.assertEqual(grp.status_code, 201)
        parts = grp.json()["data"]["participants_list"]
        me_part = [p for p in parts if p["username"] == student.username][0]
        self.assertIn("*", me_part["contact_masked"])
        self.assertNotIn("+256772123456", str(parts))

        # 3. Student proctoring alert + AI flag + message report -> Moderator desk -> SuperAdmin escalations
        sub = self.client.post(
            f"/api/v1/quizzes/{sq_id}/submit/",
            {"answers": {str(sq_qid): 1}, "tab_switches": 3, "duration_seconds": 8},
            format="json",
        )
        self.assertEqual(sub.status_code, 201)
        sub_data = sub.json()["data"]
        self.assertTrue(sub_data["results_pending"])
        self.assertEqual(sub_data["attempt"]["proctor_status"], "ALERT")
        attempt_id = sub_data["attempt"]["id"]

        # Lecturer releases results & views anonymized struggles (no PII)
        self.client.force_authenticate(user=lecturer)
        rel = self.client.patch(f"/api/v1/quizzes/staff/quizzes/{sq_id}/", {"results_released": True}, format="json")
        self.assertEqual(rel.status_code, 200)
        struggles = self.client.get(f"/api/v1/quizzes/staff/courses/{lec_cid}/struggles/")
        self.assertEqual(struggles.status_code, 200)
        self.assertNotIn(student.username, str(struggles.json()["data"]))

        # Student flags an AI response & reports Lecturer's announcement message (test path)
        self.client.force_authenticate(user=student)
        st_chat = self.client.post("/api/v1/chat/message/", {"message": "What is binary search?"}, format="json")
        self.assertIn(st_chat.status_code, (200, 201))
        ai_pub_id = st_chat.json()["data"]["assistant_message"]["public_id"]

        flag_res = self.client.post(
            "/api/v1/chatbot/flags/",
            {"message_public_id": ai_pub_id, "category": "HALLUCINATION", "details": "Needs citation"},
            format="json",
        )
        self.assertEqual(flag_res.status_code, 201)
        flag_id = flag_res.json()["data"]["id"]

        chan_msgs = self.client.get(f"/api/v1/messages/threads/{chan_id}/").json()["data"]
        target_msg_id = chan_msgs[0]["id"]
        rep_res = self.client.post(
            f"/api/v1/messages/messages/{target_msg_id}/report/",
            {"reason": "SPAM", "details": "Duplicate notice"},
            format="json",
        )
        self.assertEqual(rep_res.status_code, 201)
        rep_id = rep_res.json()["data"]["id"]

        # Moderator reviews all queues, escalates, locks thread, mutes student, checks audit logs
        self.client.force_authenticate(user=moderator)
        self.assertEqual(self.client.get("/api/v1/chatbot/moderation/flags/").status_code, 200)
        esc_flag = self.client.patch(
            f"/api/v1/chatbot/moderation/flags/{flag_id}/",
            {"status": "ESCALATED", "moderator_notes": "Verify citation policy"},
            format="json",
        )
        self.assertEqual(esc_flag.status_code, 200)

        self.assertEqual(self.client.get("/api/v1/quizzes/moderation/proctoring/").status_code, 200)
        esc_proc = self.client.patch(
            f"/api/v1/quizzes/moderation/proctoring/{attempt_id}/",
            {"proctor_status": "ESCALATED", "proctor_notes": "3 tab switches"},
            format="json",
        )
        self.assertEqual(esc_proc.status_code, 200)

        esc_rep = self.client.patch(
            f"/api/v1/messages/moderation/reports/{rep_id}/",
            {"status": "ESCALATED", "moderator_notes": "Escalating"},
            format="json",
        )
        self.assertEqual(esc_rep.status_code, 200)

        lock_res = self.client.post(f"/api/v1/messages/moderation/threads/{chan_id}/action/", {"action": "lock"}, format="json")
        self.assertEqual(lock_res.status_code, 200)
        self.assertTrue(lock_res.json()["data"]["is_locked"])

        mute_res = self.client.post(
            f"/api/v1/auth/moderation/users/{student.id}/action/",
            {"action": "mute", "hours": 12, "reason": "Test mute"},
            format="json",
        )
        self.assertEqual(mute_res.status_code, 200)

        self.client.force_authenticate(user=student)
        blocked_send = self.client.post(f"/api/v1/messages/threads/{grp.json()['data']['id']}/send/", {"body": "Muted"}, format="json")
        self.assertEqual(blocked_send.status_code, 403)

        self.client.force_authenticate(user=moderator)
        audit_res = self.client.get("/api/v1/auth/moderation/audit-logs/")
        self.assertEqual(audit_res.status_code, 200)

        # 4. Super Admin: create user, 6-slide Home Page slideshow (7th blocked), retention policy, resolve escalations
        self.client.force_authenticate(user=superadmin)
        new_u = self.client.post(
            "/api/v1/auth/users/create/",
            {
                "username": "created.sec",
                "email": "created@school.ug",
                "password": "StrongPassword123!",
                "first_name": "Created",
                "last_name": "Teacher",
                "role": "TEACHER",
                "institution_type": "SECONDARY",
            },
            format="json",
        )
        self.assertEqual(new_u.status_code, 201)

        for idx in range(1, 7):
            sl = self.client.post(
                "/api/v1/site-appearance/slides/",
                {"image_url": f"https://example.com/ku-slide-{idx}.jpg", "title": f"KU Slide {idx}", "order": idx},
                format="json",
            )
            self.assertEqual(sl.status_code, 201)
        sl7 = self.client.post(
            "/api/v1/site-appearance/slides/",
            {"image_url": "https://example.com/ku-slide-7.jpg", "title": "Overflow"},
            format="json",
        )
        self.assertEqual(sl7.status_code, 400)

        tog = self.client.patch(
            "/api/v1/site-appearance/", {"hero_slideshow_enabled": True, "hero_slide_interval_ms": 4000}, format="json"
        )
        self.assertEqual(tog.status_code, 200)

        pub_sa = APIClient().get("/api/v1/site-appearance/")
        self.assertEqual(pub_sa.status_code, 200)
        self.assertTrue(pub_sa.json()["data"]["hero_slideshow_enabled"])
        self.assertEqual(len(pub_sa.json()["data"]["slides"]), 6)

        ret = self.client.patch("/api/v1/admin/retention-policy/", {"message_retention_days": 180}, format="json")
        self.assertEqual(ret.status_code, 200)
        self.assertEqual(ret.json()["data"]["message_retention_days"], 180)

        esc_list = self.client.get("/api/v1/admin/escalations/")
        self.assertEqual(esc_list.status_code, 200)
        self.assertEqual(len(esc_list.json()["data"]["ai_flags"]), 1)
        res_esc = self.client.patch(
            "/api/v1/admin/escalations/", {"kind": "ai_flag", "id": flag_id, "resolution": "CONFIRMED"}, format="json"
        )
        self.assertEqual(res_esc.status_code, 200)
        self.assertTrue(ChatMessage.objects.filter(public_id=ai_pub_id).exists())

    def test_traffic_voice_reply_delete_friend_posts_and_ai_disclaimer(self):
        from datetime import timedelta
        import io
        from PIL import Image
        from django.utils import timezone
        from apps.messaging.models import FriendPost

        # 1. Start direct chat between Alice and Bob
        self.client.force_authenticate(user=self.alice)
        dm = self.client.post(
            "/api/v1/messages/start/",
            {"recipient_username": "bob.ku", "message": "Voice & Video test thread"},
            format="json",
        )
        self.assertEqual(dm.status_code, 201)
        tid = dm.json()["data"]["thread_id"]
        first_msg_id = dm.json()["data"]["message"]["id"]

        # 2. Voice note (AUDIO) & compressed Video (VIDEO) uploads
        voice_file = SimpleUploadedFile("note.webm", b"WEBM_AUDIO_BYTES", content_type="audio/webm")
        v_resp = self.client.post(
            f"/api/v1/messages/threads/{tid}/send/",
            {"message_type": "AUDIO", "attachment": voice_file},
            format="multipart",
        )
        self.assertEqual(v_resp.status_code, 201)
        self.assertEqual(v_resp.json()["data"]["message"]["message_type"], "AUDIO")

        vid_file = SimpleUploadedFile("clip.webm", b"WEBM_VIDEO_BYTES", content_type="video/webm")
        vid_resp = self.client.post(
            f"/api/v1/messages/threads/{tid}/send/",
            {"message_type": "VIDEO", "attachment": vid_file},
            format="multipart",
        )
        self.assertEqual(vid_resp.status_code, 201)
        self.assertEqual(vid_resp.json()["data"]["message"]["message_type"], "VIDEO")

        # 3. Inline reply + Delete for Me + Delete for Everyone authorization
        self.client.force_authenticate(user=self.bob)
        rep = self.client.post(
            f"/api/v1/messages/threads/{tid}/send/",
            {"body": "Got your message!", "reply_to_id": first_msg_id},
            format="json",
        )
        self.assertEqual(rep.status_code, 201)
        bob_msg_id = rep.json()["data"]["message"]["id"]
        self.assertEqual(rep.json()["data"]["message"]["reply_to_preview"]["id"], first_msg_id)

        # Non-writer Alice cannot delete Bob's message for everyone
        self.client.force_authenticate(user=self.alice)
        forbid_del = self.client.post(
            f"/api/v1/messages/messages/{bob_msg_id}/delete/", {"scope": "everyone"}, format="json"
        )
        self.assertEqual(forbid_del.status_code, 403)

        # Delete for Me removes it only for Alice
        del_me = self.client.post(
            f"/api/v1/messages/messages/{bob_msg_id}/delete/", {"scope": "me"}, format="json"
        )
        self.assertEqual(del_me.status_code, 200)
        alice_msgs = self.client.get(f"/api/v1/messages/threads/{tid}/").json()["data"]
        self.assertFalse(any(m["id"] == bob_msg_id for m in alice_msgs))

        # Writer Bob deletes for everyone -> masked everywhere
        self.client.force_authenticate(user=self.bob)
        del_all = self.client.post(
            f"/api/v1/messages/messages/{bob_msg_id}/delete/", {"scope": "everyone"}, format="json"
        )
        self.assertEqual(del_all.status_code, 200)
        self.assertTrue(del_all.json()["data"]["deleted_for_everyone"])
        self.assertEqual(del_all.json()["data"]["body"], "This message was deleted")

        # 4. Friend Post: max 5 photos enforced, 10h expiry, emoji/text comments, system & quiz headlines
        def _make_img(name):
            buf = io.BytesIO()
            Image.new("RGB", (8, 8), (16, 185, 129)).save(buf, format="JPEG")
            return SimpleUploadedFile(name, buf.getvalue(), content_type="image/jpeg")

        six_photos = [_make_img(f"p{i}.jpg") for i in range(6)]
        over_post = self.client.post(
            "/api/v1/messages/friend-posts/",
            {"headline": "Too many photos", "photos": six_photos},
            format="multipart",
        )
        self.assertEqual(over_post.status_code, 400)

        five_photos = [_make_img(f"ok{i}.jpg") for i in range(5)]
        self.client.force_authenticate(user=self.alice)
        ok_post = self.client.post(
            "/api/v1/messages/friend-posts/",
            {"headline": "Ggaba Hackathon Recap", "caption": "5 photos from today", "photos": five_photos},
            format="multipart",
        )
        self.assertEqual(ok_post.status_code, 201)
        fp_data = ok_post.json()["data"]
        fp_id = fp_data["id"]
        self.assertEqual(len(fp_data["photos"]), 5)
        self.assertGreaterEqual(fp_data["minutes_remaining"], 590)

        # Friend Bob comments with emoji + text
        self.client.force_authenticate(user=self.bob)
        c_res = self.client.post(
            f"/api/v1/messages/friend-posts/{fp_id}/comments/",
            {"emoji": "🔥", "body": "Great work team!"},
            format="json",
        )
        self.assertEqual(c_res.status_code, 201)

        # Admin notification + quiz creation auto-publish to Friend Post headlines
        admin = User.objects.create_user(
            username="fp.admin", email="fpadmin@ku.ac.ug", password="Pass1234!", role="ADMIN", email_verified=True
        )
        self.client.force_authenticate(user=admin)
        n_res = self.client.post(
            "/api/v1/notifications/admin/send/",
            {"category": "SYSTEM_UPGRADE", "target": "all", "title": "System Upgrade v2.5", "message": "Faster chat"},
            format="json",
        )
        self.assertEqual(n_res.status_code, 201)
        q_res = self.client.post(
            "/api/v1/quizzes/admin/quizzes/",
            {
                "title": "Database Indexing Challenge",
                "course_code": "CSC205",
                "questions": [
                    {
                        "question_text": "What speeds up WHERE lookups?",
                        "options": ["B-Tree Index", "DROP TABLE", "SLEEP", "Comments"],
                        "correct_index": 0,
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(q_res.status_code, 201)

        self.client.force_authenticate(user=self.bob)
        feed = self.client.get("/api/v1/messages/friend-posts/").json()["data"]
        post_types = {p["post_type"] for p in feed}
        self.assertIn("SYSTEM_UPGRADE", post_types)
        self.assertIn("QUIZ_ALERT", post_types)
        self.assertIn("USER_STATUS", post_types)

        # Expired (>10h) post disappears from feed and rejects new comments
        FriendPost.objects.filter(pk=fp_id).update(expires_at=timezone.now() - timedelta(minutes=1))
        feed_after = self.client.get("/api/v1/messages/friend-posts/").json()["data"]
        self.assertFalse(any(p["id"] == fp_id for p in feed_after))
        exp_c = self.client.post(f"/api/v1/messages/friend-posts/{fp_id}/comments/", {"emoji": "❤️"}, format="json")
        self.assertEqual(exp_c.status_code, 410)

        # 4b. Friend Post video status: >3 min rejected, 2m25s auto-splits into 3x1min slides, 45s is 1 slide
        self.client.force_authenticate(user=self.alice)
        too_long_vid = SimpleUploadedFile("long.mp4", b"FAKE_MP4", content_type="video/mp4")
        v_over = self.client.post(
            "/api/v1/messages/friend-posts/",
            {"headline": "Too long", "video": too_long_vid, "video_duration_seconds": "181"},
            format="multipart",
        )
        self.assertEqual(v_over.status_code, 400)

        split_vid = SimpleUploadedFile("split.mp4", b"FAKE_MP4_2", content_type="video/mp4")
        v_split = self.client.post(
            "/api/v1/messages/friend-posts/",
            {"headline": "Campus Tour", "video": split_vid, "video_duration_seconds": "145"},
            format="multipart",
        )
        self.assertEqual(v_split.status_code, 201)
        slides = v_split.json()["data"]["video_slides"]
        self.assertEqual(len(slides), 3)
        self.assertEqual((slides[0]["start_seconds"], slides[0]["end_seconds"]), (0.0, 60.0))
        self.assertEqual((slides[1]["start_seconds"], slides[1]["end_seconds"]), (60.0, 120.0))
        self.assertEqual((slides[2]["start_seconds"], slides[2]["end_seconds"]), (120.0, 145.0))

        short_vid = SimpleUploadedFile("short.mp4", b"FAKE_MP4_3", content_type="video/mp4")
        v_short = self.client.post(
            "/api/v1/messages/friend-posts/",
            {"headline": "Quick Clip", "video": short_vid, "video_duration_seconds": "45"},
            format="multipart",
        )
        self.assertEqual(v_short.status_code, 201)
        self.assertEqual(len(v_short.json()["data"]["video_slides"]), 1)

        # 4c. Private reply from group chat opens 1-on-1 inbox cleanly without leaking to group
        grp = self.client.post("/api/v1/messages/threads/create-group/", {"title": "Project Alpha"}, format="json").json()["data"]
        grp_id = grp["id"]
        from apps.messaging.models import MessageThread

        MessageThread.objects.get(pk=grp_id).participants.add(self.bob)
        self.client.post(f"/api/v1/messages/threads/{grp_id}/send/", {"body": "Hello"}, format="json")

        self.client.force_authenticate(user=self.bob)
        open_dm = self.client.post("/api/v1/messages/start/", {"recipient_username": "alice.ku", "message": ""}, format="json")
        self.assertEqual(open_dm.status_code, 200)
        self.assertIsNone(open_dm.json()["data"]["message"])
        dm_tid = open_dm.json()["data"]["thread_id"]
        priv_send = self.client.post(
            f"/api/v1/messages/threads/{dm_tid}/send/",
            {
                "body": "Hey Alice, replying privately!",
                "metadata": {"private_reply_quote": {"sender_name": "Alice Nakalema", "group_title": "Project Alpha", "body": "Hello"}},
            },
            format="json",
        )
        self.assertEqual(priv_send.status_code, 201)
        self.assertEqual(priv_send.json()["data"]["message"]["metadata"]["private_reply_quote"]["body"], "Hello")
        grp_msgs = self.client.get(f"/api/v1/messages/threads/{grp_id}/").json()["data"]
        self.assertFalse(any("replying privately" in (m.get("body") or "") for m in grp_msgs))

        # 5. AI fee/meals variation advisory present on fees enquiry, omitted on Python coding query
        fee_chat = self.client.post(
            "/api/v1/chat/message/",
            {"message": "What are Kampala University tuition fees and hostel meal charges?"},
            format="json",
        )
        self.assertIn(fee_chat.status_code, (200, 201))
        self.assertIn("can change from time to time", fee_chat.json()["data"]["assistant_message"]["content"])

        code_chat = self.client.post(
            "/api/v1/chat/message/",
            {"message": "Write a Python function to reverse a string"},
            format="json",
        )
        self.assertIn(code_chat.status_code, (200, 201))
        self.assertNotIn("fee structures", code_chat.json()["data"]["assistant_message"]["content"])

    def test_phase1_messenger_ux_reactions_pin_unmask_and_ai_quiz_me(self):
        from apps.accounts.models import StudentProfile
        from apps.messaging.models import MessageThread

        StudentProfile.objects.update_or_create(
            user=self.alice,
            defaults={
                "phone": "+256772555111",
                "campus": "Ggaba",
                "department": "Computing & IT",
                "programme": "BSc Computer Science",
                "year_of_study": 3,
                "onboarding_completed": True,
            },
        )
        charlie = User.objects.create_user(
            username="charlie.ku",
            email="charlie@ku.ac.ug",
            password="Password123!",
            first_name="Charlie",
            last_name="Okello",
            email_verified=True,
        )

        # 1. Start DM between Alice and Bob, send message, test reactions & pinning
        self.client.force_authenticate(user=self.alice)
        dm = self.client.post("/api/v1/messages/start/", {"recipient_username": "bob.ku", "message": "Hello Bob!"}, format="json")
        self.assertIn(dm.status_code, (200, 201))
        dm_id = dm.json()["data"]["thread_id"]
        msg_id = dm.json()["data"]["message"]["id"]

        # Toggle reaction on & off
        r1 = self.client.post(f"/api/v1/messages/messages/{msg_id}/react/", {"emoji": "👍"}, format="json")
        self.assertEqual(r1.status_code, 200)
        self.assertTrue(any(r["emoji"] == "👍" and r["count"] == 1 and r["reacted_by_me"] for r in r1.json()["data"]["reactions"]))

        r2 = self.client.post(f"/api/v1/messages/messages/{msg_id}/react/", {"emoji": "👍"}, format="json")
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.json()["data"]["reactions"], [])

        # Pin message in DM & verify thread list exposes pinned_message
        p1 = self.client.post(f"/api/v1/messages/messages/{msg_id}/pin/", format="json")
        self.assertEqual(p1.status_code, 200)
        self.assertTrue(p1.json()["data"]["is_pinned"])
        threads_alice = self.client.get("/api/v1/messages/threads/").json()["data"]
        dm_entry = next(t for t in threads_alice if t["id"] == dm_id)
        self.assertEqual(dm_entry["pinned_message"]["id"], msg_id)

        # Group pinning permission: non-admin member (Bob) gets 403, creator (Alice) succeeds
        grp = self.client.post("/api/v1/messages/threads/create-group/", {"title": "BIT 3102 Study Group"}, format="json").json()["data"]
        grp_id = grp["id"]
        MessageThread.objects.get(pk=grp_id).participants.add(self.bob)
        g_msg = self.client.post(f"/api/v1/messages/threads/{grp_id}/send/", {"body": "@kuenquiry explain pointers in C"}, format="json")
        self.assertEqual(g_msg.status_code, 201)
        self.assertIsNotNone(g_msg.json()["data"]["ai_reply"])
        g_msg_id = g_msg.json()["data"]["message"]["id"]

        self.client.force_authenticate(user=self.bob)
        p_forbid = self.client.post(f"/api/v1/messages/messages/{g_msg_id}/pin/", format="json")
        self.assertEqual(p_forbid.status_code, 403)

        self.client.force_authenticate(user=self.alice)
        p_ok = self.client.post(f"/api/v1/messages/messages/{g_msg_id}/pin/", format="json")
        self.assertEqual(p_ok.status_code, 200)
        self.assertTrue(p_ok.json()["data"]["is_pinned"])

        # 2. Per-chat Contact Unmasking: Bob sees Alice masked until Alice approves, and Charlie STILL sees Alice masked
        self.client.force_authenticate(user=self.bob)
        bob_threads = self.client.get("/api/v1/messages/threads/").json()["data"]
        alice_dm = next(t for t in bob_threads if t["id"] == dm_id)
        self.assertEqual(alice_dm["recipient"]["unmask_status"], "NONE")
        self.assertEqual(alice_dm["recipient"]["unmasked_phone"], "")

        req_u = self.client.post("/api/v1/messages/contacts/unmask/", {"peer_username": "alice.ku", "action": "request"}, format="json")
        self.assertEqual(req_u.status_code, 200)

        self.client.force_authenticate(user=self.alice)
        app_u = self.client.post("/api/v1/messages/contacts/unmask/", {"peer_username": "bob.ku", "action": "approve"}, format="json")
        self.assertEqual(app_u.status_code, 200)

        self.client.force_authenticate(user=self.bob)
        bob_threads_after = self.client.get("/api/v1/messages/threads/").json()["data"]
        alice_dm_after = next(t for t in bob_threads_after if t["id"] == dm_id)
        self.assertEqual(alice_dm_after["recipient"]["unmask_status"], "APPROVED")
        self.assertEqual(alice_dm_after["recipient"]["unmasked_phone"], "+256772555111")

        # Charlie must NOT see Alice's unmasked phone
        self.client.force_authenticate(user=charlie)
        c_dm = self.client.post("/api/v1/messages/start/", {"recipient_username": "alice.ku", "message": "Hi Alice"}, format="json")
        c_dm_id = c_dm.json()["data"]["thread_id"]
        c_threads = self.client.get("/api/v1/messages/threads/").json()["data"]
        c_alice = next(t for t in c_threads if t["id"] == c_dm_id)
        self.assertEqual(c_alice["recipient"]["unmask_status"], "NONE")
        self.assertEqual(c_alice["recipient"]["unmasked_phone"], "")

        # 3. Shared AI_CARD & QUIZ_RESULT cards
        self.client.force_authenticate(user=self.alice)
        card_res = self.client.post(
            f"/api/v1/messages/threads/{dm_id}/send/",
            {
                "body": "KU Exam Portal Info",
                "message_type": "AI_CARD",
                "metadata": {"title": "KU Exam Portal", "summary": "Check marks at https://eportal.ku.ac.ug"},
            },
            format="json",
        )
        self.assertEqual(card_res.status_code, 201)
        self.assertEqual(card_res.json()["data"]["message"]["message_type"], "AI_CARD")

        # 4. AI Institutional Knowledge (Exam Portal + KU history) & Broader C Tutor
        marks_chat = self.client.post("/api/v1/chat/message/", {"message": "Where can I check my final exam marks when released?"}, format="json")
        self.assertIn(marks_chat.status_code, (200, 201))
        self.assertIn("eportal.ku.ac.ug", marks_chat.json()["data"]["assistant_message"]["content"])

        ku_info = self.client.post("/api/v1/chat/message/", {"message": "When was Kampala University founded and who are the directors?"}, format="json")
        self.assertIn(ku_info.status_code, (200, 201))
        self.assertIn("1999", ku_info.json()["data"]["assistant_message"]["content"])
        self.assertIn("ku.ac.ug", ku_info.json()["data"]["assistant_message"]["content"])

        c_chat = self.client.post("/api/v1/chat/message/", {"message": "Show me a C program with pointers and structs"}, format="json")
        self.assertIn(c_chat.status_code, (200, 201))
        self.assertIn("stdio.h", c_chat.json()["data"]["assistant_message"]["content"])

        # 5. "Quiz Me on This" & Post-Quiz "Ask AI to Elaborate"
        qm = self.client.post(
            "/api/v1/quizzes/quiz-me/",
            {"topic": "Pointers in C", "content": "Pointers store memory addresses in C.", "num_questions": 5},
            format="json",
        )
        self.assertEqual(qm.status_code, 201)
        self.assertEqual(len(qm.json()["data"]["quiz"]["questions"]), 5)

        elab = self.client.post(
            "/api/v1/quizzes/explain-question/",
            {
                "question_text": "What does the & operator do in C?",
                "chosen_answer": "Dereferences a pointer",
                "correct_answer": "Returns the memory address of a variable",
                "follow_up": "Can you give a short example?",
            },
            format="json",
        )
        self.assertEqual(elab.status_code, 200)
        self.assertIn("memory address", elab.json()["data"]["explanation"].lower())

    def test_phase2_cgpa_weak_topics_discovery_and_kb_lifecycle(self):
        from datetime import timedelta
        from django.utils import timezone
        from apps.accounts.models import StudentProfile
        from apps.knowledge_base.models import KnowledgeGap
        from apps.quizzes.models import Quiz, QuizAttempt

        k_admin = User.objects.create_user(
            username="kadmin_p2", email="kadmin_p2@ku.ac.ug", password="Pass1234!", role="KNOWLEDGE_ADMIN", email_verified=True
        )
        StudentProfile.objects.update_or_create(
            user=self.alice,
            defaults={"campus": "Ggaba", "department": "Computing & IT", "programme": "BIT", "onboarding_completed": True},
        )
        StudentProfile.objects.update_or_create(
            user=self.bob,
            defaults={"campus": "Ggaba", "department": "Computing & IT", "programme": "BIT", "onboarding_completed": True},
        )

        # 1. CGPA & Retake Impact Simulator (including retake replacement math)
        self.client.force_authenticate(user=self.alice)
        sim = self.client.post(
            "/api/v1/chat/cgpa-simulate/",
            {
                "current_cgpa": 3.0,
                "completed_credit_units": 30,
                "courses": [
                    {"name": "Algorithms", "credit_units": 4, "grade": "A", "is_retake": False},
                    {"name": "Operating Systems", "credit_units": 3, "grade": "B+", "is_retake": True, "previous_gp": 0.0},
                ],
            },
            format="json",
        )
        self.assertEqual(sim.status_code, 200)
        sim_data = sim.json()["data"]
        self.assertGreater(sim_data["projected_cgpa"], 3.0)
        self.assertEqual(sim_data["total_credit_units_after"], 34.0)  # Retake CU not double-counted
        self.assertIn("Honours", sim_data["classification"])

        # 2. Diagnostic Weak-Topic Remediation
        qz = Quiz.objects.create(title="Pointers Drill", course_code="CSC210", department="Computing & IT", campus="Ggaba")
        QuizAttempt.objects.create(user=self.alice, quiz=qz, score=1, total=5, campus="Ggaba")
        wt = self.client.get("/api/v1/quizzes/weak-topics/")
        self.assertEqual(wt.status_code, 200)
        weak_list = wt.json()["data"]["weak_topics"]
        self.assertTrue(any(w["course_code"] == "CSC210" and w["needs_remediation"] for w in weak_list))

        # 3. Course-Matched Study Partner & Group Discovery + One-Click Join
        self.client.force_authenticate(user=self.bob)
        grp = self.client.post("/api/v1/messages/threads/create-group/", {"title": "BIT 3102 Evening Study"}, format="json").json()["data"]
        grp_id = grp["id"]

        self.client.force_authenticate(user=self.alice)
        disc = self.client.get("/api/v1/messages/study-discovery/")
        self.assertEqual(disc.status_code, 200)
        disc_data = disc.json()["data"]
        self.assertTrue(any(p["username"] == "bob.ku" and "Same Programme" in p["match_reasons"] for p in disc_data["matched_peers"]))
        self.assertTrue(any(g["id"] == grp_id for g in disc_data["matched_groups"]))

        join_r = self.client.post(f"/api/v1/messages/threads/{grp_id}/join/")
        self.assertEqual(join_r.status_code, 200)
        self.assertEqual(join_r.json()["data"]["thread_id"], grp_id)

        # 4. KB Lifecycle: Expiry auto-archive, Versioning + Rollback, Sandbox Test, Cluster Promotion, Analytics
        self.client.force_authenticate(user=k_admin)
        yesterday = (timezone.localdate() - timedelta(days=1)).isoformat()
        exp_doc = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {"title": "Old Semester Fees 2025", "extracted_text": "Old fee circular text.", "valid_until": yesterday},
            format="json",
        )
        self.assertEqual(exp_doc.status_code, 201)
        exp_id = exp_doc.json()["data"]["id"]

        # Listing triggers auto-archiving of expired docs
        listed = self.client.get("/api/v1/knowledge/rag-documents/").json()["data"]
        exp_item = next(d for d in listed if d["id"] == exp_id)
        self.assertTrue(exp_item["is_archived"])
        self.assertTrue(exp_item["is_expired"])

        # Draft -> Edit (v2) -> Rollback (v3 restoring v1) -> Approve
        draft = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {"title": "Late Registration Policy", "extracted_text": "Late registration carries a 50,000 UGX surcharge after week 3.", "approval_status": "DRAFT"},
            format="json",
        ).json()["data"]
        draft_id = draft["id"]

        # Sandbox test against DRAFT document before publishing
        sb = self.client.post(
            "/api/v1/knowledge/sandbox-test/",
            {"document_id": draft_id, "question": "What is the late registration surcharge?"},
            format="json",
        )
        self.assertEqual(sb.status_code, 200)
        self.assertIn("50,000", sb.json()["data"]["preview_answer"])

        # Edit creates v2, rollback restores v1 text as v3
        upd = self.client.patch(
            f"/api/v1/knowledge/rag-documents/{draft_id}/",
            {"extracted_text": "Erroneous draft edit."},
            format="json",
        ).json()["data"]
        self.assertEqual(upd["version"], 2)

        rb = self.client.post(f"/api/v1/knowledge/rag-documents/{draft_id}/rollback/", {"version": 1}, format="json")
        self.assertEqual(rb.status_code, 200)
        self.assertEqual(rb.json()["data"]["version"], 3)
        self.assertIn("50,000", rb.json()["data"]["excerpt"])

        # Unanswered Query Cluster & One-Click FAQ Promotion
        gap = KnowledgeGap.objects.create(
            question="How do I apply for a dead year at Kampala University?",
            normalized="how do i apply for a dead year at kampala university",
            occurrences=14,
        )
        cl = self.client.get("/api/v1/knowledge/unanswered-clusters/")
        self.assertEqual(cl.status_code, 200)
        self.assertTrue(any(c["id"] == gap.id for c in cl.json()["data"]["clusters"]))

        prom = self.client.post(
            "/api/v1/knowledge/unanswered-clusters/promote/",
            {"gap_id": gap.id, "answer": "Submit a formal dead year application letter to the Academic Registrar before exams."},
            format="json",
        )
        self.assertEqual(prom.status_code, 201)
        self.assertTrue(prom.json()["data"]["gap_resolved"])

        # Deflection & Engagement Analytics
        an = self.client.get("/api/v1/knowledge/analytics/")
        self.assertEqual(an.status_code, 200)
        an_data = an.json()["data"]
        self.assertIn("deflection_rate_pct", an_data)
        self.assertTrue(any(d["id"] == exp_id for d in an_data["expiring_docs"]))

    def test_phase3_smart_escalation_faq_flag_timed_mute_and_kb_notifications(self):
        from apps.knowledge_base.models import KnowledgeGap
        from apps.notifications.models import Notification

        staff_officer = User.objects.create_user(
            username="desk_officer", email="desk@ku.ac.ug", password="Pass1234!", role="STAFF", email_verified=True
        )
        k_admin = User.objects.create_user(
            username="kadmin_p3", email="kadmin_p3@ku.ac.ug", password="Pass1234!", role="KNOWLEDGE_ADMIN", email_verified=True
        )

        # 1. Student starts AI chat, then escalates to Support Ticket with transcript attached
        self.client.force_authenticate(user=self.alice)
        chat_r = self.client.post("/api/v1/chat/message/", {"message": "My BIT 3102 exam mark is missing on the portal"}, format="json")
        self.assertIn(chat_r.status_code, (200, 201))
        session_id = chat_r.json()["data"]["session"]["public_id"]

        depts = self.client.get("/api/v1/support/departments/")
        self.assertEqual(depts.status_code, 200)
        self.assertTrue(len(depts.json()["data"]) >= 3)

        t_create = self.client.post(
            "/api/v1/support/tickets/",
            {
                "subject": "Missing BIT 3102 Final Exam Mark",
                "description": "I sat the exam at Ggaba campus but my mark is not showing.",
                "session_id": session_id,
                "include_conversation": True,
            },
            format="json",
        )
        self.assertEqual(t_create.status_code, 201)
        t_pub_id = t_create.json()["data"]["public_id"]

        # 2. Escalation Desk Officer views ticket + attached transcript, replies, resolves, and flags for FAQ
        self.client.force_authenticate(user=staff_officer)
        t_detail = self.client.get(f"/api/v1/support/tickets/{t_pub_id}/")
        self.assertEqual(t_detail.status_code, 200)
        self.assertIn("BIT 3102", t_detail.json()["data"]["conversation_excerpt"])

        t_reply = self.client.post(
            f"/api/v1/support/tickets/{t_pub_id}/comments/",
            {"body": "We have contacted the Faculty Registrar to upload your mark.", "internal": False},
            format="json",
        )
        self.assertEqual(t_reply.status_code, 201)

        t_flag = self.client.post(f"/api/v1/support/tickets/{t_pub_id}/flag-for-faq/", format="json")
        self.assertEqual(t_flag.status_code, 201)
        self.assertTrue(KnowledgeGap.objects.filter(pk=t_flag.json()["data"]["gap_id"]).exists())

        # 3. Knowledge Activation Notification broadcasts to active students
        self.client.force_authenticate(user=k_admin)
        before_cnt = Notification.objects.filter(recipient=self.alice).count()
        kb_pub = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "Semester 2 Exam Timetable 2026",
                "extracted_text": "Semester 2 exams begin on Monday 9:00 AM across all KU campuses.",
                "approval_status": "APPROVED",
                "notify_students": True,
            },
            format="json",
        )
        self.assertEqual(kb_pub.status_code, 201)
        self.assertGreaterEqual(kb_pub.json()["data"]["notified_students"], 1)
        self.assertGreater(Notification.objects.filter(recipient=self.alice).count(), before_cnt)

        # 4. Smart Timed Mute (mute_hours=8 -> muted_until set; mute_hours=0 -> cleared)
        self.client.force_authenticate(user=self.alice)
        dm = self.client.post("/api/v1/messages/start/", {"recipient_username": "bob.ku", "message": "Lecture starting!"}, format="json")
        dm_id = dm.json()["data"]["thread_id"]
        m_on = self.client.post(f"/api/v1/messages/threads/{dm_id}/preferences/", {"mute_hours": 8}, format="json")
        self.assertEqual(m_on.status_code, 200)
        self.assertTrue(m_on.json()["data"]["is_muted"])
        self.assertIsNotNone(m_on.json()["data"]["muted_until"])

        m_off = self.client.post(f"/api/v1/messages/threads/{dm_id}/preferences/", {"mute_hours": 0}, format="json")
        self.assertEqual(m_off.status_code, 200)
        self.assertFalse(m_off.json()["data"]["is_muted"])
        self.assertIsNone(m_off.json()["data"]["muted_until"])

    def test_developer_console_feedback_marquee_directory_and_ai_tutor_upgrade(self):
        from apps.accounts.models import StudentProfile
        from apps.notifications.models import Notification

        dev = User.objects.create_user(
            username="dev_user", email="dev@ku.ac.ug", password="Pass1234!", role="DEVELOPER", email_verified=True
        )
        lec = User.objects.create_user(
            username="ku_lecturer", email="lec_ku@ku.ac.ug", password="Pass1234!", role="LECTURER", first_name="Dr. Musa", email_verified=True
        )
        StudentProfile.objects.update_or_create(
            user=lec,
            defaults={"university": "Kampala University", "campus": "Ggaba", "department": "Computing & IT", "registration_type": "LECTURER", "onboarding_completed": True},
        )
        StudentProfile.objects.update_or_create(
            user=self.alice,
            defaults={"university": "Kampala University", "campus": "Ggaba", "department": "Computing & IT", "programme": "BIT", "year_of_study": 2, "onboarding_completed": True},
        )
        StudentProfile.objects.update_or_create(
            user=self.bob,
            defaults={"university": "Kampala University", "campus": "Ggaba", "department": "Computing & IT", "programme": "BIT", "year_of_study": 2, "onboarding_completed": True},
        )

        # 1. User Review & Feedback (200-word cap enforced + valid submission)
        self.client.force_authenticate(user=self.alice)
        too_long = "word " * 205
        fb_fail = self.client.post("/api/v1/feedback-review/", {"category": "TECHNICAL", "message": too_long}, format="json")
        self.assertEqual(fb_fail.status_code, 400)

        fb_ok = self.client.post(
            "/api/v1/feedback-review/",
            {"category": "USER_FRIENDLY", "message": "The Messenger swipe and AI tutor are super smooth on my phone!"},
            format="json",
        )
        self.assertEqual(fb_ok.status_code, 201)
        fb_id = fb_ok.json()["data"]["id"]

        # 2. Developer Console: overview, feedbacks, create KB Admin, clear cache, marquee (<=30 words), recycle, broadcast
        self.client.force_authenticate(user=dev)
        ov = self.client.get("/api/v1/developer/overview/")
        self.assertEqual(ov.status_code, 200)
        self.assertEqual(ov.json()["data"]["health"]["database"], "ok")

        fb_list = self.client.get("/api/v1/developer/feedbacks/")
        self.assertEqual(fb_list.status_code, 200)
        self.assertTrue(any(f["id"] == fb_id for f in fb_list.json()["data"]))

        cc = self.client.post("/api/v1/developer/clear-cache/")
        self.assertEqual(cc.status_code, 200)
        self.assertTrue(cc.json()["data"]["cache_cleared"])

        adm_r = self.client.post(
            "/api/v1/developer/admins/",
            {"username": "new_kb_adm", "email": "newkbadm@ku.ac.ug", "password": "Password123!", "role": "KNOWLEDGE_ADMIN"},
            format="json",
        )
        self.assertEqual(adm_r.status_code, 201)

        mq_fail = self.client.patch("/api/v1/developer/marquee/", {"marquee_text": "word " * 35, "marquee_active": True}, format="json")
        self.assertEqual(mq_fail.status_code, 400)

        mq_ok = self.client.patch("/api/v1/developer/marquee/", {"marquee_text": "KuEnquiry v2 development update live!", "marquee_active": True}, format="json")
        self.assertEqual(mq_ok.status_code, 200)
        sa = self.client.get("/api/v1/site-appearance/").json()["data"]
        self.assertTrue(sa["marquee_active"])

        # Developer broadcasts notification -> Alice deletes it after reading
        b_not = self.client.post(
            "/api/v1/notifications/admin/send/",
            {"title": "Dev Update", "message": "New AI coding features active!", "target": "students"},
            format="json",
        )
        self.assertEqual(b_not.status_code, 201)

        rec = self.client.get("/api/v1/developer/recycle-container/")
        self.assertEqual(rec.status_code, 200)
        self.assertEqual(rec.json()["data"]["retention_days"], 30)

        self.client.force_authenticate(user=self.alice)
        notif = Notification.objects.filter(recipient=self.alice, title="Dev Update").first()
        self.assertIsNotNone(notif)
        del_n = self.client.delete(f"/api/v1/notifications/{notif.id}/")
        self.assertEqual(del_n.status_code, 200)

        # 3. Friends (KU students & lecturers), Directory filters (campus/course/dept/year), Classmates & Open Friend Posts
        pymk = self.client.get("/api/v1/auth/people-you-may-know/").json()["data"]
        self.assertTrue(any(u["username"] == "ku_lecturer" for u in pymk))

        dir_f = self.client.get("/api/v1/auth/directory/?filter=all&campus=Ggaba&course=BIT&year=2").json()["data"]
        self.assertTrue(any(u["username"] == "bob.ku" for u in dir_f))

        cm = self.client.get("/api/v1/auth/directory/?filter=classmates").json()["data"]
        self.assertTrue(any(u["username"] == "bob.ku" for u in cm))

        # 4. AI Tutor: short keyword, ATM program, 3-Q inline quiz & 3 tailored follow-ups
        atm = self.client.post("/api/v1/chat/message/", {"message": "Write a simple ATM machine program in Python"}, format="json")
        self.assertIn(atm.status_code, (200, 201))
        atm_msg = atm.json()["data"]["assistant_message"]
        self.assertEqual(len(atm_msg["suggestions"]), 3)

        qz = self.client.post("/api/v1/chat/message/", {"message": "quiz"}, format="json")
        self.assertIn(qz.status_code, (200, 201))
        self.assertIn("answer key", qz.json()["data"]["assistant_message"]["content"].lower())

    def test_admin_user_details_roles_suspend_notify_and_delete(self):
        """Admin sees full user details, exact DEVELOPER role, suspends with notification, and deletes accounts."""
        from apps.accounts.models import Friendship, StudentProfile
        from apps.messaging.models import MessageThread
        from apps.notifications.models import Notification

        admin_u = User.objects.create_user(
            username="admin_mgmt_tester",
            email="adminmgmt@ku.ac.ug",
            password="Password123!",
            role=User.Role.ADMIN,
            is_staff=True,
        )
        dev_u = User.objects.create_user(
            username="dev_role_check",
            email="devrole@ku.ac.ug",
            password="Password123!",
            role=User.Role.DEVELOPER,
            is_staff=True,
        )
        target_u = User.objects.create_user(
            username="student_detail_target",
            email="detailtarget@ku.ac.ug",
            password="Password123!",
            first_name="Sarah",
            last_name="Namono",
            role=User.Role.STUDENT,
        )
        prof, _ = StudentProfile.objects.get_or_create(user=target_u)
        prof.university = "Kampala University"
        prof.campus = "Ggaba"
        prof.programme = "BSc Computer Science"
        prof.department = "Computer Science and Information Technology"
        prof.year_of_study = 3
        prof.semester = 1
        prof.bio = "Final year CS student"
        prof.save()

        Friendship.objects.create(requester=target_u, addressee=self.alice, status="ACCEPTED")
        grp = MessageThread.objects.create(
            title="BCS Year 3 Study Group",
            thread_type="GROUP",
            created_by=target_u,
        )
        grp.participants.add(target_u, self.alice)

        self.client.force_authenticate(user=admin_u)
        res = self.client.get("/api/v1/auth/users/")
        self.assertEqual(res.status_code, 200)
        payload = res.json()["data"]
        rows = payload["results"] if isinstance(payload, dict) and "results" in payload else payload

        dev_row = next(r for r in rows if r["username"] == "dev_role_check")
        self.assertEqual(dev_row["role"], "DEVELOPER")

        target_row = next(r for r in rows if r["username"] == "student_detail_target")
        self.assertEqual(target_row["programme"], "BSc Computer Science")
        self.assertEqual(target_row["campus"], "Ggaba")
        self.assertEqual(target_row["year_of_study"], 3)
        self.assertEqual(target_row["friends_count"], 1)
        self.assertTrue(any(g["title"] == "BCS Year 3 Study Group" for g in target_row["groups"]))

        # Suspend with reason & resume period -> Notification sent
        susp = self.client.patch(
            f"/api/v1/auth/users/{target_u.id}/",
            {
                "is_active": False,
                "suspend_reason": "Spamming course announcements",
                "resume_period": "7 days",
            },
            format="json",
        )
        self.assertEqual(susp.status_code, 200)
        self.assertFalse(susp.json()["data"]["is_active"])
        notif = Notification.objects.filter(recipient=target_u, title="Account Suspended Notice").first()
        self.assertIsNotNone(notif)
        self.assertIn("Spamming course announcements", notif.message)
        self.assertIn("7 days", notif.message)

        # Admin cannot delete self
        self_del = self.client.delete(f"/api/v1/auth/users/{admin_u.id}/")
        self.assertEqual(self_del.status_code, 400)

        # Admin deletes target user
        del_r = self.client.delete(f"/api/v1/auth/users/{target_u.id}/")
        self.assertEqual(del_r.status_code, 200)
        self.assertFalse(User.objects.filter(id=target_u.id).exists())

    @staticmethod
    def _build_minimal_pdf(pages_lines: list[list[str]]) -> bytes:
        """Build a deterministic multi-page text PDF valid for both pdfplumber and pypdf."""
        def _esc(s: str) -> str:
            return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")

        # Object numbers: 1=Catalog, 2=Pages, 3=Font, then per-page: page_obj, content_obj
        num_pages = len(pages_lines)
        objects: list[bytes] = []
        objects.append(b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
        kids = " ".join(f"{4 + i * 2} 0 R" for i in range(num_pages))
        objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids}] /Count {num_pages} >>\nendobj\n".encode("ascii"))
        objects.append(b"3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")

        for i, lines in enumerate(pages_lines):
            page_id = 4 + i * 2
            content_id = page_id + 1
            text_ops = ["BT", "/F1 11 Tf", "50 750 Td", "16 TL"]
            for idx_line, line in enumerate(lines):
                if idx_line > 0:
                    text_ops.append("T*")
                text_ops.append(f"({_esc(line)}) Tj")
            text_ops.append("ET")
            stream_bytes = "\n".join(text_ops).encode("latin-1", errors="replace")
            objects.append(
                f"{page_id} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
                f"/Resources << /Font << /F1 3 0 R >> >> /Contents {content_id} 0 R >>\nendobj\n".encode("ascii")
            )
            objects.append(
                f"{content_id} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n".encode("ascii")
                + stream_bytes
                + b"\nendstream\nendobj\n"
            )

        out = bytearray(b"%PDF-1.4\n")
        offsets = [0]
        for obj in objects:
            offsets.append(len(out))
            out.extend(obj)
        xref_pos = len(out)
        out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
        for off in offsets[1:]:
            out.extend(f"{off:010d} 00000 n \n".encode("ascii"))
        out.extend(
            f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
        )
        return bytes(out)

    def test_pdf_rag_digestion_reindex_chatbot_and_fast_boot(self):
        """End-to-end: PDF upload with tables/pages, scanned PDF failure, reindex, Student/Admin RAG, and fast boot."""
        import io
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.core.management import call_command
        from apps.accounts.models import StudentProfile
        from apps.knowledge_base.models import DocumentChunk, UploadedDocument

        # 1. Home page headers, site appearance & fast 1-trip session boot
        home_res = self.client.get("/")
        self.assertEqual(home_res.status_code, 200)
        self.assertIn("no-cache", (home_res.get("Cache-Control") or "").lower())

        app_res = self.client.get("/api/v1/site-appearance/")
        self.assertEqual(app_res.status_code, 200)

        kb_admin = User.objects.create_user(
            username="kb_pdf_tester",
            email="kbpdf@ku.ac.ug",
            password="Password123!",
            role=User.Role.KNOWLEDGE_ADMIN,
            is_staff=True,
        )
        alice_prof, _ = StudentProfile.objects.get_or_create(user=self.alice)
        alice_prof.campus = "Ggaba"
        alice_prof.university = "Kampala University"
        alice_prof.save()

        self.client.force_authenticate(user=self.alice)
        sess_res = self.client.get("/api/v1/auth/session/")
        self.assertEqual(sess_res.status_code, 200)
        sess_data = sess_res.json()["data"]
        self.assertTrue(sess_data["authenticated"])
        self.assertEqual(sess_data["profile"]["campus"], "Ggaba")

        # 2. Upload real 2-page PDF (Page 1 = Timetable & Tuition, Page 2 = Python Lecture Notes)
        pdf_bytes = self._build_minimal_pdf(
            [
                [
                    "Official Kampala University Tuition and Exam Timetable",
                    "Course: BIT 3102 Distributed Systems | Day: Monday 09:00-12:00",
                    "Venue: Room G-204 | Tuition Fee: UGX 1,480,000 per semester",
                ],
                [
                    "Kampala University Python Lecture Notes",
                    "KU Python Decorator Rule: wrap_ku_logger records execution latency in milliseconds.",
                    "Always preserve function metadata using functools.wraps.",
                ],
            ]
        )
        pdf_file = SimpleUploadedFile("ku_timetable_and_python_notes.pdf", pdf_bytes, content_type="application/pdf")

        self.client.force_authenticate(user=kb_admin)
        up_res = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "KU Timetable & Python Notes 2026",
                "campus": "ALL",
                "category_name": "Timetable",
                "approval_status": "APPROVED",
                "file": pdf_file,
            },
            format="multipart",
        )
        self.assertEqual(up_res.status_code, 201)
        up_data = up_res.json()["data"]
        self.assertEqual(up_data["status"], "READY")
        self.assertEqual(up_data["page_count"], 2)
        self.assertGreaterEqual(up_data["chunk_count"], 2)
        self.assertTrue(DocumentChunk.objects.filter(document_id=up_data["id"], page_number=1).exists())
        self.assertTrue(DocumentChunk.objects.filter(document_id=up_data["id"], page_number=2).exists())

        # Upload a Jinja-campus-specific PDF
        jinja_bytes = self._build_minimal_pdf(
            [["Jinja Campus Hostel Fee Schedule: Single room UGX 620,000 per semester at Jinja Campus."]]
        )
        jinja_file = SimpleUploadedFile("jinja_hostels.pdf", jinja_bytes, content_type="application/pdf")
        j_res = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "Jinja Campus Hostel Schedule",
                "campus": "Jinja",
                "category_name": "Fees",
                "approval_status": "APPROVED",
                "file": jinja_file,
            },
            format="multipart",
        )
        self.assertEqual(j_res.status_code, 201)
        self.assertEqual(j_res.json()["data"]["status"], "READY")

        # Upload a zero-text blank image PDF -> must mark FAILED with clear reason
        img_buf = io.BytesIO()
        Image.new("RGB", (80, 80), "white").save(img_buf, format="PDF")
        blank_pdf = SimpleUploadedFile("scanned_blank.pdf", img_buf.getvalue(), content_type="application/pdf")
        fail_res = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "Scanned Blank Policy",
                "campus": "ALL",
                "approval_status": "APPROVED",
                "file": blank_pdf,
            },
            format="multipart",
        )
        self.assertEqual(fail_res.status_code, 201)
        self.assertEqual(fail_res.json()["data"]["status"], "FAILED")
        self.assertTrue(len(fail_res.json()["data"]["error_message"]) > 10)

        # 3. Student (Ggaba) queries uploaded Timetable & Python Lecture Notes PDFs
        self.client.force_authenticate(user=self.alice)
        tt_chat = self.client.post(
            "/api/v1/chat/message/",
            {"message": "BIT 3102 timetable and tuition"},
            format="json",
        )
        self.assertEqual(tt_chat.status_code, 201)
        tt_msg = tt_chat.json()["data"]["assistant_message"]
        self.assertTrue(tt_msg["grounded"])
        self.assertIn("G-204", tt_msg["content"])
        self.assertIn("1,480,000", tt_msg["content"])
        self.assertEqual(tt_msg["sources"][0]["page_number"], 1)

        py_chat = self.client.post(
            "/api/v1/chat/message/",
            {"message": "Explain wrap_ku_logger in Python lecture notes"},
            format="json",
        )
        self.assertEqual(py_chat.status_code, 201)
        py_msg = py_chat.json()["data"]["assistant_message"]
        self.assertTrue(py_msg["grounded"])
        self.assertIn("wrap_ku_logger", py_msg["content"])
        self.assertEqual(py_msg["sources"][0]["page_number"], 2)

        # Campus isolation for Ggaba student on generic hostel query (Jinja-only doc excluded)
        ggaba_hostel = self.client.post(
            "/api/v1/chat/message/",
            {"message": "What is the hostel fee schedule?"},
            format="json",
        )
        self.assertEqual(ggaba_hostel.status_code, 201)
        self.assertNotIn("620,000", ggaba_hostel.json()["data"]["assistant_message"]["content"])

        # Admin testing Jinja Hostel Fee gets the Jinja document answer
        self.client.force_authenticate(user=kb_admin)
        admin_hostel = self.client.post(
            "/api/v1/chat/message/",
            {"message": "Jinja Campus Hostel Fee Schedule"},
            format="json",
        )
        self.assertEqual(admin_hostel.status_code, 201)
        self.assertIn("620,000", admin_hostel.json()["data"]["assistant_message"]["content"])

        # 4. Simulate legacy broken PDF record -> Re-digest via API & management command
        legacy_bytes = self._build_minimal_pdf(
            [["Senate Circular KU-2026-99: Graduation clearance starts on 15 October at Main Hall."]]
        )
        legacy_doc = UploadedDocument.objects.create(
            title="Senate Circular Graduation Clearance",
            file=SimpleUploadedFile("legacy_circular.pdf", legacy_bytes, content_type="application/pdf"),
            extracted_text="%PDF-1.4\n/FlateDecode binary garbage",
            chunk_count=1,
            status=UploadedDocument.DocStatus.PROCESSED,
            approval_status=UploadedDocument.ApprovalStatus.APPROVED,
            campus="ALL",
            uploaded_by=kb_admin,
        )
        reidx_res = self.client.post("/api/v1/knowledge/rag-documents/reindex-all/", {}, format="json")
        self.assertEqual(reidx_res.status_code, 200)
        legacy_doc.refresh_from_db()
        self.assertEqual(legacy_doc.status, UploadedDocument.DocStatus.READY)
        self.assertIn("KU-2026-99", legacy_doc.extracted_text)

        call_command("reindex_rag_documents")

        circ_chat = self.client.post(
            "/api/v1/chat/message/",
            {"message": "When does graduation clearance KU-2026-99 start?"},
            format="json",
        )
        self.assertEqual(circ_chat.status_code, 201)
        self.assertIn("15 October", circ_chat.json()["data"]["assistant_message"]["content"])

    def test_pdf_focused_chunking_synthesis_and_readonly_storage(self):
        """Verify header/footer stripping, section-level chunking, off-topic isolation, synthesis, and OSError fallback."""
        from unittest.mock import patch
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.knowledge_base.models import DocumentChunk, UploadedDocument

        kb_admin = User.objects.create_user(
            username="kb_synthesis_admin",
            email="kbsynth@ku.ac.ug",
            password="Password123!",
            role=User.Role.KNOWLEDGE_ADMIN,
            is_staff=True,
        )

        # 1. Multi-section Timetable & Policy PDF with running headers/footers across 2 pages
        timetable_pdf = self._build_minimal_pdf(
            [
                [
                    "KAMPALA UNIVERSITY OFFICIAL CIRCULAR",
                    "1. BIT 3102 EXAM TIMETABLE",
                    "Course BIT 3102 Distributed Systems Exam Date is Wednesday 18 December 09:00 AM at Room G-204.",
                    "2. LIBRARY BORROWING RULES",
                    "Students may borrow at most 3 textbooks for 7 days and late fines are UGX 2,000 per day.",
                    "Page 1 of 2",
                ],
                [
                    "KAMPALA UNIVERSITY OFFICIAL CIRCULAR",
                    "3. RETAKE AND SUPPLEMENTARY FEES",
                    "Undergraduate retake fee per paper is UGX 100,000 paid before examination permit issuance.",
                    "Page 2 of 2",
                ],
            ]
        )
        self.client.force_authenticate(user=kb_admin)
        up1 = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "2026 Exam Timetable & Policy",
                "campus": "ALL",
                "category_name": "Timetable",
                "approval_status": "APPROVED",
                "file": SimpleUploadedFile("2026_exam_timetable.pdf", timetable_pdf, content_type="application/pdf"),
            },
            format="multipart",
        )
        self.assertEqual(up1.status_code, 201)
        d1 = up1.json()["data"]
        self.assertEqual(d1["status"], "READY")
        self.assertGreaterEqual(d1["chunks_indexed"], 3)

        # Verify running headers/footers stripped and headings split into separate chunks
        chunk_contents = list(
            DocumentChunk.objects.filter(document_id=d1["id"]).values_list("heading", "content")
        )
        all_chunk_blob = "\n".join(c for _, c in chunk_contents)
        self.assertNotIn("Page 1 of 2", all_chunk_blob)
        self.assertNotIn("KAMPALA UNIVERSITY OFFICIAL CIRCULAR", all_chunk_blob)
        self.assertTrue(any("BIT 3102" in h and "LIBRARY" not in c for h, c in chunk_contents))

        # 2. Multi-section Python Lecture Notes PDF
        notes_pdf = self._build_minimal_pdf(
            [
                [
                    "1. Python Variables",
                    "Python variables store values dynamically without explicit type declarations like int x = 5.",
                    "2. Functions in Python",
                    "A Python function is defined with the def keyword, accepts parameters, and returns results using return.",
                    "Using return sends a computed value back to the caller cleanly.",
                    "Page 1 of 1",
                ]
            ]
        )
        up2 = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "Python Lecture Notes",
                "campus": "ALL",
                "category_name": "Lecture Notes",
                "approval_status": "APPROVED",
                "file": SimpleUploadedFile("python_lecture_notes.pdf", notes_pdf, content_type="application/pdf"),
            },
            format="multipart",
        )
        self.assertEqual(up2.status_code, 201)
        self.assertEqual(up2.json()["data"]["status"], "READY")

        # 3. Student queries specific topic -> receives synthesized focused answer with no off-topic spillover
        self.client.force_authenticate(user=self.alice)
        q_exam = self.client.post(
            "/api/v1/chat/message/",
            {"message": "When is the BIT 3102 exam?"},
            format="json",
        )
        self.assertEqual(q_exam.status_code, 201)
        exam_ans = q_exam.json()["data"]["assistant_message"]["content"]
        self.assertIn("18 December", exam_ans)
        self.assertIn("G-204", exam_ans)
        self.assertIn("Source: 2026 Exam Timetable & Policy", exam_ans)
        self.assertNotIn("LIBRARY BORROWING RULES", exam_ans)
        self.assertNotIn("Page 1 of 2", exam_ans)
        self.assertNotIn("[Table", exam_ans)

        q_fn = self.client.post(
            "/api/v1/chat/message/",
            {"message": "Make me understand functions in Python"},
            format="json",
        )
        self.assertEqual(q_fn.status_code, 201)
        fn_ans = q_fn.json()["data"]["assistant_message"]["content"]
        self.assertIn("def", fn_ans.lower())
        self.assertIn("return", fn_ans.lower())
        self.assertIn("Source: Python Lecture Notes", fn_ans)
        self.assertNotIn("Python Variables", fn_ans)

        # 4. Read-only filesystem (OSError on file storage save) still digests PDF bytes cleanly
        ro_pdf = self._build_minimal_pdf([["Bursar Fees Notice: Semester functional fee is UGX 250,000."]])
        self.client.force_authenticate(user=kb_admin)
        orig_create = UploadedDocument.objects.create

        def _fail_first_file_save(*args, **kwargs):
            if kwargs.get("file") is not None:
                raise OSError("Read-only file system")
            return orig_create(*args, **kwargs)

        with patch.object(UploadedDocument.objects, "create", side_effect=_fail_first_file_save):
            ro_res = self.client.post(
                "/api/v1/knowledge/rag-documents/",
                {
                    "title": "ReadOnly Functional Fee Notice",
                    "campus": "ALL",
                    "category_name": "Fees",
                    "approval_status": "APPROVED",
                    "file": SimpleUploadedFile("readonly_fee.pdf", ro_pdf, content_type="application/pdf"),
                },
                format="multipart",
            )
        self.assertEqual(ro_res.status_code, 201)
        ro_data = ro_res.json()["data"]
        self.assertEqual(ro_data["status"], "READY")
        self.assertGreater(ro_data["chunks_indexed"], 0)
        self.assertIn("250,000", UploadedDocument.objects.get(id=ro_data["id"]).extracted_text)

    def test_internal_roles_hidden_and_emails_masked_for_regular_users(self):
        """Internal/admin/staff accounts stay hidden from regular users and emails are masked anti-scam."""
        from datetime import timedelta
        from django.utils import timezone
        from apps.accounts.models import Friendship, StudentProfile, UserContact, mask_email
        from apps.messaging.models import FriendPost

        StudentProfile.objects.update_or_create(
            user=self.alice,
            defaults={
                "university": "Kampala University",
                "campus": "Ggaba",
                "department": "Computer Science",
                "programme": "BIT",
                "year_of_study": 2,
                "registration_type": "STUDENT",
                "onboarding_completed": True,
                "show_email": True,
            },
        )
        StudentProfile.objects.update_or_create(
            user=self.bob,
            defaults={
                "university": "Kampala University",
                "campus": "Ggaba",
                "department": "Computer Science",
                "programme": "BIT",
                "year_of_study": 2,
                "registration_type": "STUDENT",
                "onboarding_completed": True,
                "show_email": True,
            },
        )
        self.bob.email = "amina.namukasa@ku.ac.ug"
        self.bob.save(update_fields=["email"])

        lecturer = User.objects.create_user(
            username="lec_visible", email="lecturer.k@ku.ac.ug", password="Pass1234!", role="LECTURER", email_verified=True
        )
        StudentProfile.objects.update_or_create(
            user=lecturer,
            defaults={"university": "Kampala University", "campus": "Ggaba", "department": "Computer Science", "registration_type": "LECTURER", "onboarding_completed": True},
        )
        teacher = User.objects.create_user(
            username="teach_visible", email="sam@gmail.com", password="Pass1234!", role="TEACHER", email_verified=True
        )
        StudentProfile.objects.update_or_create(
            user=teacher,
            defaults={"university": "Kampala University", "campus": "Ggaba", "department": "Computer Science", "registration_type": "TEACHER", "onboarding_completed": True},
        )

        # Create all internal privileged roles (even when StudentProfile.registration_type defaults to STUDENT)
        internal_specs = [
            ("priv_super", "super@ku.ac.ug", "SUPERADMIN", False, False),
            ("priv_admin", "adm@ku.ac.ug", "ADMIN", False, False),
            ("priv_kadmin", "kadmin@ku.ac.ug", "KNOWLEDGE_ADMIN", False, False),
            ("priv_mod", "mod@ku.ac.ug", "MODERATOR", False, False),
            ("priv_dev", "devpriv@ku.ac.ug", "DEVELOPER", False, False),
            ("priv_staff", "staffpriv@ku.ac.ug", "STAFF", False, False),
            ("priv_isstaff", "hiddenstaff@ku.ac.ug", "STUDENT", True, False),
        ]
        internal_users = {}
        for uname, uemail, urole, is_stf, is_sup in internal_specs:
            u = User.objects.create_user(
                username=uname,
                email=uemail,
                password="Pass1234!",
                role=urole,
                is_staff=is_stf,
                is_superuser=is_sup,
                email_verified=True,
            )
            StudentProfile.objects.update_or_create(
                user=u,
                defaults={
                    "university": "Kampala University",
                    "campus": "Ggaba",
                    "department": "Computer Science",
                    "programme": "BIT",
                    "year_of_study": 2,
                    "registration_type": "STUDENT",
                    "onboarding_completed": True,
                },
            )
            internal_users[uname] = u

        # Seed a legacy friendship/contact pointing to an internal account to verify QuerySet filtering
        Friendship.objects.create(requester=self.alice, addressee=internal_users["priv_mod"], status="ACCEPTED")
        Friendship.objects.create(requester=self.alice, addressee=self.bob, status="ACCEPTED")
        UserContact.objects.create(owner=self.alice, contact_user=internal_users["priv_kadmin"])
        UserContact.objects.create(owner=self.alice, contact_user=self.bob)

        # Seed both an internal personal FriendPost (must hide) and a SYSTEM_UPDATE post (must stay visible without admin email)
        FriendPost.objects.create(
            author=internal_users["priv_dev"],
            post_type=FriendPost.PostType.USER_STATUS,
            headline="Internal Dev Status",
            expires_at=timezone.now() + timedelta(hours=5),
        )
        FriendPost.objects.create(
            author=internal_users["priv_admin"],
            post_type=FriendPost.PostType.SYSTEM_UPDATE,
            headline="Platform Notice",
            expires_at=timezone.now() + timedelta(hours=5),
        )
        FriendPost.objects.create(
            author=self.bob,
            post_type=FriendPost.PostType.USER_STATUS,
            headline="Bob Study Session",
            expires_at=timezone.now() + timedelta(hours=5),
        )

        # Helper assertion
        self.assertEqual(mask_email("amina.namukasa@ku.ac.ug"), "am***a@ku.ac.ug")
        self.assertEqual(mask_email("sam@gmail.com"), "s***m@gmail.com")

        self.client.force_authenticate(user=self.alice)
        hidden_names = set(internal_users.keys())

        # 1. User Directory (all + classmates) excludes all internal roles and exposes masked emails only
        for url in ("/api/v1/auth/directory/", "/api/v1/auth/directory/?filter=classmates"):
            rows = self.client.get(url).json()["data"]
            unames = {r["username"] for r in rows}
            self.assertFalse(unames & hidden_names, f"Leaked internal accounts in {url}: {unames & hidden_names}")
            self.assertIn(self.bob.username, unames)
            for r in rows:
                self.assertNotIn("email", r)
                self.assertIn("***", r["email_masked"])
                self.assertIn("@", r["email_masked"])

        # Directory (all) still includes LECTURER and TEACHER
        all_unames = {r["username"] for r in self.client.get("/api/v1/auth/directory/").json()["data"]}
        self.assertIn("lec_visible", all_unames)
        self.assertIn("teach_visible", all_unames)

        # 2. People You May Know excludes all internal accounts even when registration_type=STUDENT
        pymk = self.client.get("/api/v1/auth/people-you-may-know/").json()["data"]
        pymk_names = {r["username"] for r in pymk}
        self.assertFalse(pymk_names & hidden_names)
        self.assertIn("lec_visible", pymk_names)
        self.assertIn("teach_visible", pymk_names)

        # 3. Friends & Contacts exclude internal accounts and mask peer emails
        friends = self.client.get("/api/v1/auth/friends/").json()["data"]
        self.assertEqual({f["username"] for f in friends}, {self.bob.username})
        self.assertEqual(friends[0]["email_masked"], "am***a@ku.ac.ug")
        self.assertNotIn("email", friends[0])

        contacts = self.client.get("/api/v1/auth/contacts/").json()["data"]
        self.assertEqual({c["username"] for c in contacts}, {self.bob.username})
        self.assertEqual(contacts[0]["email_masked"], "am***a@ku.ac.ug")
        self.assertNotIn("email", contacts[0])

        # 4. Study discovery excludes internal accounts and masks peer emails
        disc = self.client.get("/api/v1/messages/study-discovery/").json()["data"]["matched_peers"]
        disc_names = {p["username"] for p in disc}
        self.assertFalse(disc_names & hidden_names)
        bob_disc = next(p for p in disc if p["username"] == self.bob.username)
        self.assertEqual(bob_disc["email_masked"], "am***a@ku.ac.ug")
        self.assertNotIn("email", bob_disc)

        # 5. Direct targeting of internal accounts fails with 404 across endpoints
        for target_u in hidden_names:
            self.assertEqual(self.client.get(f"/api/v1/auth/profile/{target_u}/").status_code, 404)
            self.assertEqual(self.client.post("/api/v1/auth/friends/add/", {"username": target_u}, format="json").status_code, 404)
            self.assertEqual(self.client.post("/api/v1/auth/contacts/save/", {"username": target_u}, format="json").status_code, 404)
            self.assertEqual(self.client.post("/api/v1/messages/start/", {"recipient_username": target_u, "message": "hi"}, format="json").status_code, 404)

        # Public profile of regular peer masks email instead of exposing raw email
        bob_pub = self.client.get(f"/api/v1/auth/profile/{self.bob.username}/").json()["data"]
        self.assertEqual(bob_pub["email_masked"], "am***a@ku.ac.ug")
        self.assertEqual(bob_pub["email"], "am***a@ku.ac.ug")
        self.assertNotIn("amina.namukasa@ku.ac.ug", str(bob_pub))

        # 6. Group creation filters out internal users and masks member emails
        grp = self.client.post(
            "/api/v1/messages/threads/create-group/",
            {"title": "Privacy Study Group", "participants": [self.bob.username, "priv_super", "priv_staff", "priv_isstaff"]},
            format="json",
        )
        self.assertEqual(grp.status_code, 201)
        g_data = grp.json()["data"]
        self.assertEqual({inv["username"] for inv in g_data["pending_invites"]}, {self.bob.username})

        # Direct chat thread recipient masks peer email
        dm = self.client.post(
            "/api/v1/messages/start/",
            {"recipient_username": self.bob.username, "message": "Hello classmate"},
            format="json",
        )
        self.assertEqual(dm.status_code, 201)
        threads = self.client.get("/api/v1/messages/threads/").json()["data"]
        bob_thread = next(t for t in threads if t["id"] == dm.json()["data"]["thread_id"])
        self.assertEqual(bob_thread["recipient"]["email_masked"], "am***a@ku.ac.ug")
        self.assertNotIn("amina.namukasa@ku.ac.ug", str(bob_thread))

        # 7. Friend Posts hide internal USER_STATUS posts and anonymize SYSTEM_UPDATE author + mask peer email
        fps = self.client.get("/api/v1/messages/friend-posts/").json()["data"]
        headlines = {p["headline"] for p in fps}
        self.assertNotIn("Internal Dev Status", headlines)
        self.assertIn("Platform Notice", headlines)
        self.assertIn("Bob Study Session", headlines)
        sys_post = next(p for p in fps if p["headline"] == "Platform Notice")
        self.assertEqual(sys_post["author_username"], "kuenquiry.system")
        self.assertEqual(sys_post["author_email_masked"], "")
        bob_post = next(p for p in fps if p["headline"] == "Bob Study Session")
        self.assertEqual(bob_post["author_email_masked"], "am***a@ku.ac.ug")
        self.assertNotIn("amina.namukasa@ku.ac.ug", str(bob_post))

        # 8. Logged-in user STILL sees their own full unmasked email in Profile & Session
        me_prof = self.client.get("/api/v1/auth/profile/").json()["data"]
        self.assertEqual(me_prof["email"], self.alice.email)
        me_sess = self.client.get("/api/v1/auth/session/").json()["data"]["user"]
        self.assertEqual(me_sess["email"], self.alice.email)

        # 9. Regular Lecturer also cannot discover internal staff/admin roles
        self.client.force_authenticate(user=lecturer)
        lec_dir_names = {r["username"] for r in self.client.get("/api/v1/auth/directory/").json()["data"]}
        self.assertFalse(lec_dir_names & hidden_names)
        self.assertIn(self.bob.username, lec_dir_names)

    def test_timetable_rag_natural_prose_and_filtering(self):
        """Timetable queries by day, subject, code, and lecturer respond in natural prose (never | tables) and filter strictly."""
        from unittest.mock import patch
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.accounts.models import StudentProfile
        from apps.chatbot.models import AISettings
        from apps.chatbot.providers import ProviderResponse
        from apps.knowledge_base.models import UploadedDocument

        kb_admin = User.objects.create_user(
            username="kb_timetable_admin",
            email="kbtime@ku.ac.ug",
            password="Password123!",
            role=User.Role.KNOWLEDGE_ADMIN,
            is_staff=True,
        )
        StudentProfile.objects.update_or_create(
            user=self.alice,
            defaults={
                "university": "Kampala University",
                "campus": "Ggaba",
                "department": "Computer Science",
                "programme": "BIT",
                "year_of_study": 1,
                "onboarding_completed": True,
            },
        )

        # Semester I Timetable PDF with pipe-formatted rows across Year 1 & Year 2, multiple days & lecturers
        sem1_pdf = self._build_minimal_pdf(
            [
                [
                    "KAMPALA UNIVERSITY SEMESTER I LECTURE TIMETABLE",
                    "Day: Monday | Time: 8:00 AM - 10:00 AM | Year: Year 1 | Programme: BCS / BIT | Course Code: CSC 1101 / BIT 1102 | Course: Introduction to Python Programming | Venue: Lab 1 (ICT Block) | Lecturer: Mr. I. D. Ssenyunja",
                    "Day: Tuesday | Time: 2:00 PM - 4:00 PM | Year: Year 1 | Programme: BCS / BIT | Course Code: CSC 1101 / BIT 1102 | Course: Introduction to Python Programming | Venue: Lab 1 (ICT Block) | Lecturer: Mr. I. D. Ssenyunja",
                    "Day: Tuesday | Time: 10:00 AM - 12:00 PM | Year: Year 2 | Programme: BIT | Course Code: BIT 2102 | Course: Data Structures and Algorithms | Venue: Room B-104 | Lecturer: Dr. Grace Okello",
                    "Day: Wednesday | Time: 8:00 AM - 10:00 AM | Year: Year 1 | Programme: BCS | Course Code: CSC 1103 | Course: Discrete Mathematics | Venue: Hall C-201 | Lecturer: Ms. Sarah Kigozi",
                ]
            ]
        )

        self.client.force_authenticate(user=kb_admin)
        up = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "Semester I CS Timetable",
                "campus": "ALL",
                "category_name": "Timetable",
                "approval_status": "APPROVED",
                "file": SimpleUploadedFile("semester1_timetable.pdf", sem1_pdf, content_type="application/pdf"),
            },
            format="multipart",
        )
        self.assertEqual(up.status_code, 201)
        doc_data = up.json()["data"]
        self.assertEqual(doc_data["status"], "READY")
        self.assertGreater(doc_data["chunks_indexed"], 0)
        self.assertTrue(UploadedDocument.objects.filter(id=doc_data["id"]).exists())

        self.client.force_authenticate(user=self.alice)

        # 1a. Query by DAY as Year 1 student -> ONLY Tuesday Year 1 session in natural prose, no |, no Monday/Wednesday, no Year 2
        res_tue_y1 = self.client.post("/api/v1/chat/message/", {"message": "What do we study on Tuesday?"}, format="json")
        self.assertEqual(res_tue_y1.status_code, 201)
        ans_tue_y1 = res_tue_y1.json()["data"]["assistant_message"]["content"]
        self.assertNotIn("|", ans_tue_y1)
        self.assertIn("Tuesday", ans_tue_y1)
        self.assertIn("Introduction to Python Programming", ans_tue_y1)
        self.assertIn("Mr. I. D. Ssenyunja", ans_tue_y1)
        self.assertNotIn("Discrete Mathematics", ans_tue_y1)
        self.assertNotIn("Data Structures and Algorithms", ans_tue_y1)
        self.assertNotIn("Monday", ans_tue_y1)
        self.assertNotIn("Wednesday", ans_tue_y1)

        # 1b. Query by DAY without year_of_study -> includes BOTH Year 1 & Year 2 Tuesday sessions labeled by year, no Monday/Wednesday, no |
        StudentProfile.objects.filter(user=self.alice).update(year_of_study=None)
        self.alice.refresh_from_db()
        res_tue_all = self.client.post("/api/v1/chat/message/", {"message": "What do we study on Tuesday?"}, format="json")
        self.assertEqual(res_tue_all.status_code, 201)
        ans_tue_all = res_tue_all.json()["data"]["assistant_message"]["content"]
        self.assertNotIn("|", ans_tue_all)
        self.assertIn("Year 1", ans_tue_all)
        self.assertIn("Year 2", ans_tue_all)
        self.assertIn("Introduction to Python Programming", ans_tue_all)
        self.assertIn("Data Structures and Algorithms", ans_tue_all)
        self.assertNotIn("Discrete Mathematics", ans_tue_all)

        # Restore Year 1 cohort context
        StudentProfile.objects.filter(user=self.alice).update(year_of_study=1)
        self.alice.refresh_from_db()

        # 2. Query by SUBJECT -> routes to RAG timetable (not CS Tutor!) and returns ONLY Data Structures in prose
        res_subj = self.client.post("/api/v1/chat/message/", {"message": "When is Data Structures?"}, format="json")
        self.assertEqual(res_subj.status_code, 201)
        ans_subj = res_subj.json()["data"]["assistant_message"]["content"]
        self.assertNotIn("|", ans_subj)
        self.assertIn("Data Structures and Algorithms", ans_subj)
        self.assertIn("Room B-104", ans_subj)
        self.assertIn("Dr. Grace Okello", ans_subj)
        self.assertNotIn("Discrete Mathematics", ans_subj)
        self.assertNotIn("Introduction to Python Programming", ans_subj)

        # 3. Query by COURSE CODE -> even for Year 1 student asking about Year 2 BIT 2102, returns BIT 2102 + Dr. Grace Okello in prose
        res_code = self.client.post("/api/v1/chat/message/", {"message": "Who teaches BIT 2102?"}, format="json")
        self.assertEqual(res_code.status_code, 201)
        ans_code = res_code.json()["data"]["assistant_message"]["content"]
        self.assertNotIn("|", ans_code)
        self.assertIn("Dr. Grace Okello", ans_code)
        self.assertIn("BIT 2102", ans_code)
        self.assertNotIn("Mr. I. D. Ssenyunja", ans_code)

        # 4. Query by LECTURER -> returns Mr. Ssenyunja's Monday + Tuesday sessions in prose, excluding other lecturers
        res_lec = self.client.post("/api/v1/chat/message/", {"message": "When does Mr. Ssenyunja teach?"}, format="json")
        self.assertEqual(res_lec.status_code, 201)
        ans_lec = res_lec.json()["data"]["assistant_message"]["content"]
        self.assertNotIn("|", ans_lec)
        self.assertIn("Mr. I. D. Ssenyunja teaches", ans_lec)
        self.assertIn("Monday", ans_lec)
        self.assertIn("Tuesday", ans_lec)
        self.assertIn("Lab 1 (ICT Block)", ans_lec)
        self.assertNotIn("Dr. Grace Okello", ans_lec)
        self.assertNotIn("Ms. Sarah Kigozi", ans_lec)

        # 5. Post-processing Guardrail when an active LLM returns a Markdown table -> converted to natural prose with zero |
        cfg = AISettings.load()
        AISettings.objects.filter(pk=cfg.pk).update(provider="openai", enabled=True)
        fake_md_table = (
            "| Day | Time | Course | Venue | Lecturer |\n"
            "|---|---|---|---|---|\n"
            "| Monday | 8:00 AM - 10:00 AM | CSC 1101 / BIT 1102 - Introduction to Python Programming | Lab 1 (ICT Block) | Mr. I. D. Ssenyunja |"
        )
        fake_resp = ProviderResponse(text=fake_md_table, model="gpt-test", latency_ms=12)
        with patch("apps.chatbot.providers.OpenAIProvider.generate_response", return_value=fake_resp):
            res_llm = self.client.post(
                "/api/v1/chat/message/",
                {"message": "What is on Monday timetable?"},
                format="json",
            )
        AISettings.objects.filter(pk=cfg.pk).update(provider="fallback", enabled=True)
        self.assertEqual(res_llm.status_code, 201)
        ans_llm = res_llm.json()["data"]["assistant_message"]["content"]
        self.assertNotIn("|", ans_llm)
        self.assertIn("Monday", ans_llm)
        self.assertIn("Introduction to Python Programming", ans_llm)
        self.assertIn("Mr. I. D. Ssenyunja", ans_llm)
        self.assertIn("Source: Semester I CS Timetable", ans_llm)

    def test_kuenquiry_2d_timetable_category_routing_and_synthesis(self):
        """Verify 2D grid table parsing (PDF/DOCX), category intent routing, Gemini auto-activation, and abbrev-safe fallback."""
        import io
        from unittest.mock import patch
        import docx
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings
        from apps.accounts.models import StudentProfile
        from apps.chatbot.models import AISettings
        from apps.chatbot.orchestrator import _split_sentences_safe, get_provider
        from apps.chatbot.providers import GeminiProvider, ProviderResponse
        from apps.knowledge_base.document_parser import _format_table_rows, digest_uploaded_document
        from apps.knowledge_base.models import UploadedDocument

        # 1. Verify _split_sentences_safe never cuts off titles/abbreviations
        abbrev_parts = _split_sentences_safe(
            "Assigned lecturer is Ms. G. Nansubuga. Venue is Lab 3 (e.g. ICT Block). Exam permits apply."
        )
        self.assertEqual(len(abbrev_parts), 3)
        self.assertIn("Ms. G. Nansubuga.", abbrev_parts[0])
        self.assertIn("e.g. ICT Block", abbrev_parts[1])

        # 2. Verify 2D Grid Timetable Extraction binds Day + Time + Course + Venue + Lecturer + Section
        grid = [
            ["Day", "8:00 AM - 10:00 AM", "10:30 AM - 12:30 PM", "2:00 PM - 4:00 PM"],
            ["Monday", "CSC 1101 - Intro to Python\nLab 1 (ICT Block)\nMr. I. D. Ssenyunja", "", ""],
            ["Wednesday", "", "", "BIT 1106 - Web Design (HTML5, CSS3 & JS)\nLab 3 (ICT Block)\nMs. G. Nansubuga"],
            ["Friday", "BIT 1106 - Web Design (Practical Workshop)\nLab 3 (ICT Block)\nMs. G. Nansubuga", "", ""],
        ]
        grid_text = _format_table_rows(grid, section_context="Year 1 — Semester I")
        self.assertIn(
            "Schedule Entry (Year 1 Semester I): On Wednesday from 2:00 PM - 4:00 PM, "
            "BIT 1106 - Web Design (HTML5, CSS3 & JS) takes place at Venue: Lab 3 (ICT Block), taught by Lecturer: Ms. G. Nansubuga.",
            grid_text,
        )
        self.assertIn("On Friday from 8:00 AM - 10:00 AM", grid_text)

        # Verify DOCX 2D timetable ingestion via python-docx
        d = docx.Document()
        d.add_heading("Year 1 — Semester I", level=2)
        tbl = d.add_table(rows=len(grid), cols=len(grid[0]))
        for r_i, row in enumerate(grid):
            for c_i, val in enumerate(row):
                tbl.cell(r_i, c_i).text = val
        docx_buf = io.BytesIO()
        d.save(docx_buf)

        kb_admin = User.objects.create_user(
            username="kb_2d_admin",
            email="kb2d@ku.ac.ug",
            password="Password123!",
            role=User.Role.KNOWLEDGE_ADMIN,
            is_staff=True,
        )
        StudentProfile.objects.update_or_create(
            user=self.alice,
            defaults={
                "university": "Kampala University",
                "campus": "Ggaba",
                "department": "Computer Science",
                "programme": "BIT",
                "year_of_study": 1,
                "onboarding_completed": True,
            },
        )

        self.client.force_authenticate(user=kb_admin)
        up_tt = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "2026 Time Table",
                "campus": "ALL",
                "category_name": "Timetable",
                "approval_status": "APPROVED",
                "file": SimpleUploadedFile(
                    "ku_timetable_2026.docx",
                    docx_buf.getvalue(),
                    content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                ),
            },
            format="multipart",
        )
        self.assertEqual(up_tt.status_code, 201)
        tt_doc = UploadedDocument.objects.get(id=up_tt.json()["data"]["id"])
        self.assertEqual(tt_doc.status, UploadedDocument.DocStatus.READY)
        self.assertIn("Schedule Entry (Year 1 Semester I)", tt_doc.extracted_text)

        # Re-digest sanity check
        digest_uploaded_document(tt_doc)
        self.assertEqual(tt_doc.status, UploadedDocument.DocStatus.READY)

        # Upload Graduation Circular PDF
        circ_pdf = self._build_minimal_pdf(
            [
                [
                    "KAMPALA UNIVERSITY ACADEMIC REGISTRAR CIRCULAR",
                    "The 23rd Graduation Ceremony will be held on Saturday, 14 November 2026 at Ggaba Main Campus.",
                    "Graduands must complete financial and academic clearance signed by Ms. Harriet Nabbosa before 30 October 2026.",
                ]
            ]
        )
        up_circ = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "2026 Graduation Circular",
                "campus": "ALL",
                "category_name": "Circular",
                "approval_status": "APPROVED",
                "file": SimpleUploadedFile("graduation_circular.pdf", circ_pdf, content_type="application/pdf"),
            },
            format="multipart",
        )
        self.assertEqual(up_circ.status_code, 201)

        # Upload Python Programming Notes PDF containing a graduation dictionary trap!
        py_pdf = self._build_minimal_pdf(
            [
                [
                    "Python Programming Lecture Notes",
                    "1. Dictionaries in Python",
                    "ku_faq_kb = {'graduation': 'Check graduation dictionary example inside Python code'}",
                    "2. Functions in Python",
                    "A Python function is defined with the def keyword, accepts parameters, and returns results using return.",
                ]
            ]
        )
        up_py = self.client.post(
            "/api/v1/knowledge/rag-documents/",
            {
                "title": "Python Programming Notes",
                "campus": "ALL",
                "category_name": "Lecture Notes",
                "approval_status": "APPROVED",
                "file": SimpleUploadedFile("python_notes.pdf", py_pdf, content_type="application/pdf"),
            },
            format="multipart",
        )
        self.assertEqual(up_py.status_code, 201)

        # 3. Verify get_provider auto-activates Gemini when GEMINI_API_KEY exists even if AI_PROVIDER is "none"
        cfg = AISettings.load()
        AISettings.objects.filter(pk=cfg.pk).update(provider="", enabled=True, model="")
        cfg.refresh_from_db()
        with override_settings(AI_PROVIDER="none", GEMINI_API_KEY="test-gem-key", GEMINI_MODEL=""):
            prov = get_provider(cfg)
            self.assertIsInstance(prov, GeminiProvider)
            self.assertTrue(bool(prov.model))

        # 4. Verify offline / fallback mode gives clean non-cut-off answers across all 3 queries and never hijacks Circular
        AISettings.objects.filter(pk=cfg.pk).update(provider="fallback", enabled=True)
        self.client.force_authenticate(user=self.alice)

        q1 = self.client.post(
            "/api/v1/chat/message/",
            {"message": "When is web design according to the time table and who is the lecturer assigned for?"},
            format="json",
        )
        self.assertEqual(q1.status_code, 201)
        a1 = q1.json()["data"]["assistant_message"]["content"]
        self.assertNotIn("Here is the relevant information", a1)
        self.assertNotIn("|", a1)
        self.assertIn("BIT 1106", a1)
        self.assertIn("Wednesday", a1)
        self.assertIn("Friday", a1)
        self.assertIn("Ms. G. Nansubuga", a1)
        self.assertEqual(a1.lower().count("source:"), 1)

        q2 = self.client.post("/api/v1/chat/message/", {"message": "When is graduation"}, format="json")
        self.assertEqual(q2.status_code, 201)
        a2 = q2.json()["data"]["assistant_message"]["content"]
        self.assertIn("14 November 2026", a2)
        self.assertIn("Ggaba Main Campus", a2)
        self.assertNotIn("ku_faq_kb", a2)
        self.assertNotIn("Here is the relevant information", a2)
        self.assertEqual(a2.lower().count("source:"), 1)

        q2_clr = self.client.post("/api/v1/chat/message/", {"message": "Who signs graduation clearance?"}, format="json")
        self.assertEqual(q2_clr.status_code, 201)
        a2_clr = q2_clr.json()["data"]["assistant_message"]["content"]
        self.assertIn("Ms. Harriet Nabbosa", a2_clr)
        self.assertEqual(a2_clr.lower().count("source:"), 1)

        q3 = self.client.post(
            "/api/v1/chat/message/",
            {"message": "Make me understand functions in Python"},
            format="json",
        )
        self.assertEqual(q3.status_code, 201)
        a3 = q3.json()["data"]["assistant_message"]["content"]
        self.assertIn("def", a3.lower())
        self.assertIn("return", a3.lower())
        self.assertIn("Python Programming Notes", a3)
        self.assertEqual(a3.lower().count("source:"), 1)

        # 5. Verify Gemini LLM invocation receives chunks & produces clean single-Source output
        with override_settings(AI_PROVIDER="gemini", GEMINI_API_KEY="test-gem-key", GEMINI_MODEL="gemini-2.5-flash"):
            AISettings.objects.filter(pk=cfg.pk).update(provider="", enabled=True)
            gemini_reply = ProviderResponse(
                text=(
                    "Hello! According to the Year 1 Semester I timetable, Web Design (BIT 1106 — HTML5, CSS3 & JS) "
                    "is held on Wednesday from 2:00 PM to 4:00 PM and Friday (Practical Workshop) from 8:00 AM to 10:00 AM "
                    "in Lab 3 (ICT Block), taught by Ms. G. Nansubuga.\n\nSource: 2026 Time Table\nSource: 2026 Time Table"
                ),
                model="gemini-2.5-flash",
                latency_ms=42,
            )
            with patch("apps.chatbot.providers.GeminiProvider.generate_response", return_value=gemini_reply):
                q_gem = self.client.post(
                    "/api/v1/chat/message/",
                    {"message": "When is web design according to the time table and who is the lecturer assigned for?"},
                    format="json",
                )
        from apps.conversations.models import ChatMessage
        import os

        AISettings.objects.filter(pk=cfg.pk).update(provider="fallback", enabled=True)
        self.assertEqual(q_gem.status_code, 201)
        a_gem = q_gem.json()["data"]["assistant_message"]["content"]
        gem_msg = ChatMessage.objects.get(public_id=q_gem.json()["data"]["assistant_message"]["public_id"])
        self.assertEqual(gem_msg.provider, "gemini")
        self.assertIn("Ms. G. Nansubuga", a_gem)
        self.assertEqual(a_gem.lower().count("source:"), 1)
        if os.environ.get("KU_PRINT_TEST_OUTPUTS"):
            print("\n=== OUTPUT Q1 (FALLBACK) ===\n" + a1)
            print("\n=== OUTPUT Q1 (GEMINI SYNTHESIS) ===\n" + a_gem)
            print("\n=== OUTPUT Q2 (GRADUATION) ===\n" + a2)
            print("\n=== OUTPUT Q3 (PYTHON FUNCTIONS) ===\n" + a3)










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

    def test_admin_roles_recycle_bin_onboarding_friends_and_kuconnectai(self):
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

        # 4. Group creation with reason="Hackathon" + @kuconnectai capability response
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
            {"body": "@kuconnectai what can you do?"},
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



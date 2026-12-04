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

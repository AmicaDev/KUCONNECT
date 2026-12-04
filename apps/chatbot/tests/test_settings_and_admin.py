import pytest
from django.contrib.admin.sites import AdminSite
from django.core.exceptions import ValidationError
from django.test import RequestFactory

from apps.accounts.models import AuditLog, User
from apps.chatbot.admin import AISettingsAdmin
from apps.chatbot.models import AIProviderLog, AISettings
from apps.chatbot.prompts import DEFAULT_SYSTEM_PROMPT

pytestmark = pytest.mark.django_db


def build_request(user):
    request = RequestFactory().post("/")
    request.user = user
    return request


@pytest.fixture
def superadmin(db):
    return User.objects.create_superuser("root", "root@example.com", "a-Strong-pass-123")


def test_settings_are_a_single_row_with_safe_defaults():
    first, second = AISettings.load(), AISettings.load()
    assert first.pk == second.pk == 1 and AISettings.objects.count() == 1
    assert first.enabled and first.provider == "" and first.temperature == 0.2
    assert (first.threshold_high, first.threshold_medium, first.threshold_low) == (0.75, 0.5, 0.3)
    assert first.supported_languages == ["en", "sw"] and "verified information" in first.fallback_message
    first.full_clean()


def test_a_second_row_cannot_be_created_or_the_row_deleted():
    AISettings.load()
    AISettings(pk=7, temperature=0.9).save()
    assert AISettings.objects.count() == 1 and AISettings.load().temperature == 0.9
    with pytest.raises(ValueError):
        AISettings.load().delete()


@pytest.mark.parametrize("changes", [
    {"threshold_high": 0.4}, {"threshold_medium": 0.9}, {"threshold_low": 0.6},
    {"supported_languages": []}, {"supported_languages": ["fr"]}, {"supported_languages": "en"},
    {"temperature": 3.0}, {"max_response_tokens": 5},
])
def test_invalid_settings_are_rejected(changes):
    cfg = AISettings.load()
    for name, value in changes.items():
        setattr(cfg, name, value)
    with pytest.raises(ValidationError):
        cfg.full_clean()


def test_the_prompt_fingerprint_changes_with_the_prompt():
    cfg = AISettings.load()
    default = cfg.prompt_fingerprint
    cfg.system_prompt = "Custom rules."
    assert cfg.prompt_fingerprint != default and len(default) == 12
    cfg.system_prompt = ""
    assert cfg.prompt_fingerprint == default and DEFAULT_SYSTEM_PROMPT


def test_only_the_super_administrator_can_change_settings(make_user, superadmin):
    model_admin = AISettingsAdmin(AISettings, AdminSite())
    assert model_admin.has_change_permission(build_request(superadmin))
    admin_role = make_user("boss", role="ADMIN")
    assert model_admin.has_view_permission(build_request(admin_role))
    assert not model_admin.has_change_permission(build_request(admin_role))
    assert not model_admin.has_view_permission(build_request(make_user("stu", role="STUDENT")))
    assert not model_admin.has_delete_permission(build_request(superadmin))
    assert not model_admin.has_add_permission(build_request(superadmin))


def test_settings_changes_are_audited_without_storing_the_whole_prompt(superadmin):
    cfg = AISettings.load()
    cfg.temperature = 0.7
    cfg.system_prompt = "A new secret-ish prompt body that should not be copied into the audit log."
    AISettingsAdmin(AISettings, AdminSite()).save_model(build_request(superadmin), cfg, form=None, change=True)
    entry = AuditLog.objects.get(action="ai.settings_changed")
    assert entry.previous["temperature"] == 0.2 and entry.new["temperature"] == 0.7
    assert set(entry.new["system_prompt"]) == {"sha256", "length"}
    assert "secret-ish" not in str(entry.new) and entry.actor == superadmin
    assert AISettings.load().updated_by == superadmin


def test_saving_without_changes_writes_no_audit_entry(superadmin):
    cfg = AISettings.load()
    AISettingsAdmin(AISettings, AdminSite()).save_model(build_request(superadmin), cfg, form=None, change=True)
    assert not AuditLog.objects.filter(action="ai.settings_changed").exists()


def test_the_provider_log_has_no_message_content_fields():
    names = {f.name for f in AIProviderLog._meta.fields}
    assert names == {"id", "provider", "model", "ok", "error_kind", "latency_ms", "prompt_tokens",
                     "completion_tokens", "session_public_id", "created_at"}

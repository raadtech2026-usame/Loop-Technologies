"""Multi-language notification template defaults and rendering helpers."""

from collections.abc import Mapping
from typing import Any

# Default templates keyed by (notification_type, language).
# New languages can be added by extending this dictionary or storing
# organization overrides in the notification_templates table.
DEFAULT_TEMPLATES: dict[tuple[str, str], dict[str, str]] = {
    # English (en)
    ("appointment_confirmation", "en"): {
        "whatsapp_template_name": "medirecall_appointment_confirmation_en",
        "body": "Hello {patient_name}, your appointment at {organization_name} is scheduled for {scheduled_at} ({clinic_location}).",
    },
    ("appointment_reminder", "en"): {
        "whatsapp_template_name": "medirecall_appointment_reminder_en",
        "body": "Reminder from {organization_name}: {patient_name}, you have an appointment on {scheduled_at} at {clinic_location}.",
    },
    ("appointment_cancellation", "en"): {
        "whatsapp_template_name": "medirecall_appointment_cancelled_en",
        "body": "Hello {patient_name}, your appointment at {organization_name} on {scheduled_at} has been cancelled. Contact us to reschedule.",
    },
    ("appointment_rescheduling", "en"): {
        "whatsapp_template_name": "medirecall_appointment_rescheduled_en",
        "body": "Hello {patient_name}, your appointment at {organization_name} has been rescheduled to {scheduled_at} ({clinic_location}).",
    },
    ("followup_reminder", "en"): {
        "whatsapp_template_name": "medirecall_followup_reminder_en",
        "body": "Follow-up reminder from {organization_name}: {patient_name}, please remember your follow-up ({reason}) due on {scheduled_at}.",
    },
    ("medication_reminder", "en"): {
        "whatsapp_template_name": "medirecall_medication_reminder_en",
        "body": "Medication reminder from {organization_name}: {patient_name}, it is time for {medication_name}. {instructions}",
    },
    # Somali (so)
    ("appointment_confirmation", "so"): {
        "whatsapp_template_name": "medirecall_appointment_confirmation_so",
        "body": "Salaan {patient_name}, ballantaada {organization_name} waxaa loo qabtay {scheduled_at} ({clinic_location}).",
    },
    ("appointment_reminder", "so"): {
        "whatsapp_template_name": "medirecall_appointment_reminder_so",
        "body": "Xasuusin ka socota {organization_name}: {patient_name}, waxaad leedahay ballan {scheduled_at} goobta {clinic_location}.",
    },
    ("appointment_cancellation", "so"): {
        "whatsapp_template_name": "medirecall_appointment_cancelled_so",
        "body": "Salaan {patient_name}, ballantaadii {organization_name} ee {scheduled_at} waa la joojiyay. Fadlan nala soo xiriir.",
    },
    ("appointment_rescheduling", "so"): {
        "whatsapp_template_name": "medirecall_appointment_rescheduled_so",
        "body": "Salaan {patient_name}, ballantaadii {organization_name} waxaa loo wareejiyay {scheduled_at} ({clinic_location}).",
    },
    ("followup_reminder", "so"): {
        "whatsapp_template_name": "medirecall_followup_reminder_so",
        "body": "Xasuusin dabagal ka socota {organization_name}: {patient_name}, fadlan xasuuso dabagalkaaga ({reason}) ee {scheduled_at}.",
    },
    ("medication_reminder", "so"): {
        "whatsapp_template_name": "medirecall_medication_reminder_so",
        "body": "Xasuusin daawo ka socota {organization_name}: {patient_name}, waa waqtigii {medication_name}. {instructions}",
    },
    # Arabic (ar)
    ("appointment_confirmation", "ar"): {
        "whatsapp_template_name": "medirecall_appointment_confirmation_ar",
        "body": "مرحباً {patient_name}، تم تأكيد موعدك في {organization_name} بتاريخ {scheduled_at} ({clinic_location}).",
    },
    ("appointment_reminder", "ar"): {
        "whatsapp_template_name": "medirecall_appointment_reminder_ar",
        "body": "تذكير من {organization_name}: {patient_name}، لديك موعد في {scheduled_at} في {clinic_location}.",
    },
    ("appointment_cancellation", "ar"): {
        "whatsapp_template_name": "medirecall_appointment_cancelled_ar",
        "body": "مرحباً {patient_name}، تم إلغاء موعدك في {organization_name} بتاريخ {scheduled_at}. يرجى التواصل معنا لإعادة الجدولة.",
    },
    ("appointment_rescheduling", "ar"): {
        "whatsapp_template_name": "medirecall_appointment_rescheduled_ar",
        "body": "مرحباً {patient_name}، تم تغيير موعدك في {organization_name} إلى {scheduled_at} ({clinic_location}).",
    },
    ("followup_reminder", "ar"): {
        "whatsapp_template_name": "medirecall_followup_reminder_ar",
        "body": "تذكير متابعة من {organization_name}: {patient_name}، يرجى تذكر موعد المتابعة ({reason}) في {scheduled_at}.",
    },
    ("medication_reminder", "ar"): {
        "whatsapp_template_name": "medirecall_medication_reminder_ar",
        "body": "تذكير الدواء من {organization_name}: {patient_name}، حان وقت تناول {medication_name}. {instructions}",
    },
}


class _SafeDict(dict[str, str]):
    def __missing__(self, key: str) -> str:
        return ""


def get_default_template(notification_type: str, language: str) -> dict[str, str]:
    """Resolve template by (notification_type, language) falling back to English."""
    lang = language if language in ("en", "so", "ar") else "en"
    tpl = DEFAULT_TEMPLATES.get((notification_type, lang))
    if tpl is not None:
        return tpl
    return DEFAULT_TEMPLATES.get(
        (notification_type, "en"),
        {
            "whatsapp_template_name": f"medirecall_{notification_type}_en",
            "body": "Notification from {organization_name} for {patient_name}.",
        },
    )


def render_template_text(template_body: str, variables: Mapping[str, Any]) -> str:
    """Safely render template placeholders without raising KeyError."""
    safe_vars = _SafeDict({k: str(v) if v is not None else "" for k, v in variables.items()})
    return template_body.format_map(safe_vars).strip()

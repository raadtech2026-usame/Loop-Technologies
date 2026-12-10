"""API v1 root router."""

from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.modules.admin.router import router as admin_router
from app.modules.appointments.router import router as appointments_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.followups.router import router as followups_router
from app.modules.medications.router import router as medications_router
from app.modules.notifications.router import router as notifications_router
from app.modules.organizations.router import router as organizations_router
from app.modules.patients.router import router as patients_router
from app.modules.privacy.router import admin_router as privacy_admin_router
from app.modules.privacy.router import router as privacy_router
from app.modules.reports.router import router as reports_router
from app.modules.sms.router import router as sms_router
from app.modules.subscriptions.router import router as subscriptions_router
from app.modules.whatsapp.router import router as whatsapp_router
from app.modules.workspace.router import router as workspace_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(organizations_router)
api_v1_router.include_router(patients_router)
api_v1_router.include_router(appointments_router)
api_v1_router.include_router(followups_router)
api_v1_router.include_router(medications_router)
api_v1_router.include_router(notifications_router)
api_v1_router.include_router(whatsapp_router)
api_v1_router.include_router(workspace_router)
api_v1_router.include_router(sms_router)
api_v1_router.include_router(subscriptions_router)
api_v1_router.include_router(reports_router)
api_v1_router.include_router(audit_router)
api_v1_router.include_router(admin_router)
api_v1_router.include_router(privacy_router)
api_v1_router.include_router(privacy_admin_router)

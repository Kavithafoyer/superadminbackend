from rest_framework.authentication import BaseAuthentication
from rest_framework_simplejwt.tokens import AccessToken

from .models import Partner, PartnerTeamMember


class PartnerJWTAuthentication(BaseAuthentication):
    """
    Authenticates Partner and PartnerTeamMember JWTs without affecting User JWTAuthentication.
    Place before JWTAuthentication in REST_FRAMEWORK['DEFAULT_AUTHENTICATION_CLASSES'].
    """

    def authenticate(self, request):
        header = request.META.get('HTTP_AUTHORIZATION', '')
        if not header.startswith('Bearer '):
            return None
        raw_token = header.split(' ', 1)[1].strip()
        try:
            validated = AccessToken(raw_token)
        except Exception:
            return None

        team_member_id = validated.get('partner_team_member_id')
        if team_member_id:
            member = PartnerTeamMember.objects.filter(
                id=team_member_id, Is_Deleted=False, Is_Active=True
            ).first()
            if not member:
                return None
            member.is_authenticated = True
            member.is_active = bool(member.Is_Active)
            member.is_superuser = False
            return (member, validated)

        partner_id = validated.get('partner_id')
        if partner_id:
            partner = Partner.objects.filter(id=partner_id, Is_Deleted=False).first()
            if not partner:
                return None
            partner.is_authenticated = True
            partner.is_active = True
            partner.is_superuser = False
            return (partner, validated)

        return None

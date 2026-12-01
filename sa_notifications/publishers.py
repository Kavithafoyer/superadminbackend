import datetime
import uuid
from decimal import Decimal

from django.contrib.contenttypes.models import ContentType
from django.db import models, transaction

from sa_notifications.services import NotificationService


def _to_json_safe(value):
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime.datetime, datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, dict):
        return {str(k): _to_json_safe(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_to_json_safe(v) for v in value]
    return str(value)


class EventPublisher:
    """Publishes domain model events to NotificationService after DB commit."""

    @staticmethod
    def serialize_instance(instance):
        if instance is None:
            return {}
        if isinstance(instance, dict):
            return _to_json_safe(instance)

        fields_data = {}
        meta = getattr(instance, '_meta', None)
        if meta is not None:
            for field in meta.concrete_fields:
                raw_val = getattr(instance, field.attname, None)
                fields_data[field.name] = _to_json_safe(raw_val)
                if field.attname != field.name:
                    fields_data[field.attname] = _to_json_safe(raw_val)
            fields_data['app_label'] = meta.app_label
            fields_data['model_name'] = meta.model_name
        fields_data['pk'] = _to_json_safe(getattr(instance, 'pk', None))
        fields_data['id'] = _to_json_safe(getattr(instance, 'pk', None))
        return fields_data

    @classmethod
    def publish(cls, event_type, instance, user=None, extra_data=None):
        serialized = cls.serialize_instance(instance)
        is_model_instance = isinstance(instance, models.Model) and getattr(instance, 'pk', None) is not None
        content_type_id = ContentType.objects.get_for_model(instance).pk if is_model_instance else None
        object_id = str(instance.pk) if is_model_instance else serialized.get('id')
        user_id = getattr(user, 'pk', None)
        extra_payload = _to_json_safe(extra_data or {})

        def _dispatch():
            NotificationService().process_event(
                event_type=event_type,
                context_data=serialized,
                user_id=user_id,
                extra_data=extra_payload,
                content_type_id=content_type_id,
                object_id=object_id,
            )

        transaction.on_commit(_dispatch)

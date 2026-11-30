import json
from django.conf import settings
from django.http import HttpResponse
from rest_framework import status
from rest_framework.renderers import JSONRenderer


def generate_next_id(model, serializer, field_name: str) -> str:
    """
    Generates the next sequential ID formatted as a zero-padded 9-digit string.
    Replaces ID() from CRMSuperAdmin without circular dependencies.
    """
    last = model.objects.all().order_by(field_name).last()
    if not last:
        return "000000001"
    try:
        ser = serializer(last)
        output = json.loads(JSONRenderer().render(ser.data))
        raw_val = output.get(field_name, '')
        digits = ''.join(filter(str.isdigit, str(raw_val)))
        if digits:
            intid = int(digits) + 1
        else:
            intid = 1
        return str(intid).zfill(9)
    except Exception:
        count = model.objects.count() + 1
        return str(count).zfill(9)


def requestget(model, serializer, data, page, Operator) -> object:
    """
    Paginated filter helper function.
    """
    try:
        page_size = getattr(settings, 'REST_FRAMEWORK', {}).get('PAGE_SIZE', 10)
        startval = (int(page) - 1) * page_size
        endval = int(page) * page_size

        if Operator == "and":
            count = model.objects.filter(**data).count()
            models = model.objects.filter(**data).order_by('-id')[startval:endval]
        elif Operator == "or":
            count = model.objects.filter(data).count()
            models = model.objects.filter(data).order_by('-id')[startval:endval]
        else:
            return HttpResponse(
                JSONRenderer().render({"Error": "Please send perfect Operator"}),
                content_type='application/json',
                status=status.HTTP_400_BAD_REQUEST
            )

        results = json.loads(JSONRenderer().render(serializer(models, many=True).data))
        return HttpResponse(
            JSONRenderer().render({"count": count, "page": page, "results": results}),
            content_type='application/json'
        )
    except Exception as e:
        return HttpResponse(
            JSONRenderer().render({"Error": str(e)}),
            content_type='application/json',
            status=status.HTTP_400_BAD_REQUEST
        )

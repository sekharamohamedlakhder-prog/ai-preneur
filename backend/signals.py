"""Any change to a shop's money lines makes its forecast out of date (new data_version)."""
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from .models import Transaction


@receiver(post_save, sender=Transaction)
@receiver(post_delete, sender=Transaction)
def bump(sender, instance, **kwargs):
    try:
        instance.shop.bump()
    except Exception:  # shop being deleted
        pass

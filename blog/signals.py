
import os
from django.db.models.signals import post_save, post_delete, pre_save

from django.dispatch import receiver
from channels.layers import get_channel_layer
from asgiref.sync import async_to_sync
from .models import Message, Post, Profile
from .serializers import MessageSerializer

@receiver(post_save, sender=Message)
def broadcast_message(sender, instance, created, **kwargs):
    if created:
        channel_layer = get_channel_layer()
        serialized_message = MessageSerializer(instance).data
        
        # Determine room name for recipient
        room_group_name = f"chat_{instance.recipient.id}"
        
        async_to_sync(channel_layer.group_send)(
            room_group_name,
            {
                'type': 'chat_message',
                'message': serialized_message
            }
        )

# User Profile Signals
from django.contrib.auth.models import User

@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.create(user=instance)

@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    if hasattr(instance, 'profile'):
        instance.profile.save()
    else:
        Profile.objects.create(user=instance)

# Media Cleanup Signals
@receiver(post_delete, sender=Post)
def delete_post_image(sender, instance, **kwargs):
    if instance.image:
        if os.path.isfile(instance.image.path):
            os.remove(instance.image.path)

@receiver(post_delete, sender=Profile)
def delete_profile_avatar(sender, instance, **kwargs):
    if instance.avatar:
        if os.path.isfile(instance.avatar.path):
            os.remove(instance.avatar.path)

@receiver(pre_save, sender=Post)
def auto_delete_old_post_image(sender, instance, **kwargs):
    if not instance.pk:
        return False
    try:
        old_file = Post.objects.get(pk=instance.pk).image
    except Post.DoesNotExist:
        return False
    new_file = instance.image
    if not old_file == new_file:
        if old_file and os.path.isfile(old_file.path):
            os.remove(old_file.path)

@receiver(pre_save, sender=Profile)
def auto_delete_old_avatar(sender, instance, **kwargs):
    if not instance.pk:
        return False
    try:
        old_file = Profile.objects.get(pk=instance.pk).avatar
    except Profile.DoesNotExist:
        return False
    new_file = instance.avatar
    if not old_file == new_file:
        if old_file and os.path.isfile(old_file.path):
            os.remove(old_file.path)

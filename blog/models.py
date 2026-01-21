from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify

class Category(models.Model):
    name = models.CharField(max_length=100, verbose_name="Kategoriya nomi")
    slug = models.SlugField(max_length=255, unique=True, verbose_name="Slug")

    class Meta:
        verbose_name = "Kategoriya"
        verbose_name_plural = "Kategoriyalar"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)

from django_ckeditor_5.fields import CKEditor5Field

class Post(models.Model):
    title = models.CharField(max_length=200, verbose_name="Sarlavha")
    slug = models.SlugField(max_length=255, unique=True, verbose_name="Slug")
    author = models.ForeignKey(User, related_name='posts', on_delete=models.CASCADE, null=True, blank=True, verbose_name="Muallif")
    category = models.ForeignKey(Category, related_name='posts', on_delete=models.CASCADE, verbose_name="Kategoriya")
    content = CKEditor5Field('Content', config_name='extends')
    image = models.ImageField(upload_to='posts/', blank=True, null=True, verbose_name="Rasm")
    views_count = models.PositiveIntegerField(default=0, verbose_name="Ko'rishlar soni")
    dislikes_count = models.PositiveIntegerField(default=0, verbose_name="Yoqmaganlar soni")
    published_at = models.DateTimeField(auto_now_add=True, verbose_name="Chop etilgan vaqt")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Yangilangan vaqt")

    class Meta:
        verbose_name = "Maqola"
        verbose_name_plural = "Maqolalar"
        ordering = ['-published_at']

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.title)
        super().save(*args, **kwargs)

class Comment(models.Model):
    post = models.ForeignKey(Post, related_name='comments', on_delete=models.CASCADE, verbose_name="Maqola")
    user = models.ForeignKey(User, related_name='comments', on_delete=models.CASCADE, verbose_name="Foydalanuvchi")
    content = models.TextField(verbose_name="Izoh matni")
    parent = models.ForeignKey('self', null=True, blank=True, related_name='replies', on_delete=models.CASCADE, verbose_name="Asosiy izoh")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Yaratilgan vaqt")

    class Meta:
        verbose_name = "Izoh"
        verbose_name_plural = "Izohlar"
        ordering = ['created_at']

    def __str__(self):
        return f'{self.user.username} izohi'

class Like(models.Model):
    post = models.ForeignKey(Post, related_name='likes', on_delete=models.CASCADE, verbose_name="Maqola")
    user = models.ForeignKey(User, related_name='likes', on_delete=models.CASCADE, verbose_name="Foydalanuvchi")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Vaqt")

    class Meta:
        verbose_name = "Reaksiya"
        verbose_name_plural = "Reaksiyalar"
        unique_together = ('post', 'user')

    def __str__(self):
        return f'{self.user.username} - {self.post.title}'

class Message(models.Model):
    sender = models.ForeignKey(User, related_name='sent_messages', on_delete=models.CASCADE, verbose_name="Yuboruvchi")
    recipient = models.ForeignKey(User, related_name='received_messages', on_delete=models.CASCADE, verbose_name="Qabul qiluvchi")
    content = models.TextField(verbose_name="Xabar matni")
    is_read = models.BooleanField(default=False, verbose_name="O'qilgan")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Yuborilgan vaqt")

    class Meta:
        verbose_name = "Xabar"
        verbose_name_plural = "Xabarlar"
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.sender.username} -> {self.recipient.username}'

class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile', verbose_name="Foydalanuvchi")
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True, verbose_name="Avatar")
    bio = models.TextField(max_length=500, blank=True, verbose_name="Biografiya")

    class Meta:
        verbose_name = "Profil"
        verbose_name_plural = "Profillar"

    def __str__(self):
        return f'@{self.user.username} profili'


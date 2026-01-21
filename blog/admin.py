from django.contrib import admin
from django.utils.html import format_html
from django.db.models import Count
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from .models import Category, Post, Comment, Like, Profile, Message

# Customizing Admin Site Headers
admin.site.site_header = "Lumina Blog Admin"
admin.site.site_title = "Lumina Admin Portal"
admin.site.index_title = "Platformani boshqarish"

# Custom User Admin
class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    verbose_name_plural = 'Profil'

admin.site.unregister(User)

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = (ProfileInline,)
    list_display = ('username', 'email', 'first_name', 'last_name', 'is_staff', 'user_posts_link')
    search_fields = ('username', 'email', 'first_name', 'last_name')

    class Media:
        css = {
            'all': ('blog/css/admin.css',)
        }

    def user_posts_link(self, obj):
        from django.urls import reverse
        from django.utils.http import urlencode
        count = obj.posts.count()
        url = (
            reverse("admin:blog_post_changelist")
            + "?"
            + urlencode({"author__id": f"{obj.id}"})
        )
        return format_html('<a href="{}" style="font-weight:bold; color:#2563eb;">{} ta maqola ↗</a>', url, count)
    user_posts_link.short_description = 'Maqolalari'

class CommentInline(admin.TabularInline):
    model = Comment
    extra = 0
    fields = ('user', 'content', 'created_at')
    readonly_fields = ('created_at',)

class LikeInline(admin.TabularInline):
    model = Like
    extra = 0
    readonly_fields = ('created_at',)

@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ('avatar_preview', 'user', 'bio_short', 'post_count')
    list_select_related = ('user',)
    search_fields = ('user__username', 'user__email', 'bio')
    readonly_fields = ('avatar_preview_large',)

    class Media:
        css = {
            'all': ('blog/css/admin.css',)
        }

    def bio_short(self, obj):
        return obj.bio[:50] + "..." if len(obj.bio) > 50 else obj.bio
    bio_short.short_description = 'Bio'

    def avatar_preview(self, obj):
        if obj.avatar:
            return format_html('<img src="{}" style="width: 45px; height:45px; border-radius: 50%; object-fit: cover; border: 2px solid #e2e8f0; box-shadow: 0 2px 4px rgba(0,0,0,0.05);" />', obj.avatar.url)
        return format_html('<div style="width: 45px; height:45px; border-radius: 50%; background: #f8fafc; display:flex; align-items:center; justify-content:center; font-weight:bold; color:#64748b; border: 2px solid #e2e8f0;">{}</div>', obj.user.username[0].upper())
    avatar_preview.short_description = 'Avatar'

    def avatar_preview_large(self, obj):
        if obj.avatar:
            return format_html('<img src="{}" style="max-width: 250px; border-radius: 20px; box-shadow: 0 10px 15px -3px rgba(0,0,0,0.1);" />', obj.avatar.url)
        return "Avatar yuklanmagan"

    def post_count(self, obj):
        return obj.user.posts.count()
    post_count.short_description = 'Maqolalar soni'

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'post_count')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)

    class Media:
        css = {
            'all': ('blog/css/admin.css',)
        }

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(posts_count=Count('posts'))

    def post_count(self, obj):
        return obj.posts_count
    post_count.short_description = 'Maqolalar'

@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('image_tag', 'title', 'author', 'category', 'views_count', 'likes_count', 'published_at', 'view_on_site')
    list_display_links = ('image_tag', 'title')
    list_editable = ('category',)
    list_filter = ('category', 'published_at', 'author')
    search_fields = ('title', 'content', 'author__username')
    prepopulated_fields = {'slug': ('title',)}
    date_hierarchy = 'published_at'
    readonly_fields = ('image_preview', 'views_count', 'likes_count', 'content_snippet')
    inlines = [CommentInline, LikeInline]
    list_per_page = 20
    actions = ['reset_views', 'duplicate_posts', 'export_as_csv']

    def content_snippet(self, obj):
        from django.utils.safestring import mark_safe
        return mark_safe(obj.content[:100] + "...")
    content_snippet.short_description = 'Matn qisqartmasi'

    def view_on_site(self, obj):
        url = f"http://localhost:3000/blog/{obj.slug}"
        return format_html('<a href="{}" target="_blank" style="background: #2563eb; color: white; padding: 5px 10px; border-radius: 8px; font-size: 11px; text-decoration: none; font-weight: 700; white-space: nowrap; box-shadow: 0 2px 4px rgba(37, 99, 235, 0.2);">KO\'RISH 🔗</a>', url)
    view_on_site.short_description = 'Saytda'

    def export_as_csv(self, request, queryset):
        import csv
        from django.http import HttpResponse
        
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = 'attachment; filename="posts_export.csv"'
        response.write('\ufeff'.encode('utf8')) # UTF-8 BOM for Excel
        
        writer = csv.writer(response)
        writer.writerow(['ID', 'Sarlavha', 'Muallif', 'Kategoriya', 'Ko\'rishlar', 'Sana'])
        
        for post in queryset:
            writer.writerow([post.id, post.title, post.author.username, post.category.name, post.views_count, post.published_at])
        
        return response
    export_as_csv.short_description = "Tanlanganlarni CSV shaklida yuklash"

    fieldsets = (
        ('Asosiy Ma\'lumotlar', {
            'fields': (('title', 'slug'), 'author', 'category')
        }),
        ('Kontent', {
            'fields': ('content', 'image', 'image_preview')
        }),
        ('Statistika', {
            'fields': (('views_count', 'dislikes_count'),),
            'classes': ('collapse',)
        }),
    )

    def likes_count(self, obj):
        return obj.likes.count()
    likes_count.short_description = 'Layklar'

    def image_tag(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="width: 50px; height:50px; border-radius: 8px; object-fit: cover;" />', obj.image.url)
        return "-"
    image_tag.short_description = 'Rasm'

    def image_preview(self, obj):
        if obj.image:
            return format_html('<img src="{}" style="max-width: 400px; border-radius: 12px; box-shadow: 0 4px 12px rgba(0,0,0,0.1);" />', obj.image.url)
        return "Rasm yuklanmagan"

    @admin.action(description='Tanlangan maqolalarni nusxalash')
    def duplicate_posts(self, request, queryset):
        for post in queryset:
            post.pk = None
            post.title = f"{post.title} (Nusxa)"
            post.slug = "" # Will be auto-generated in save()
            post.views_count = 0
            post.dislikes_count = 0
            post.save()
        self.message_user(request, f"{queryset.count()} ta maqoladan nusxa olindi.")

    @admin.action(description='Ko\'rishlar sonini nollash')
    def reset_views(self, request, queryset):
        queryset.update(views_count=0)
        self.message_user(request, "Tanlangan maqolalar ko'rishlar soni nollashtirildi.")

@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('user', 'post', 'parent_status', 'content_truncated', 'created_at')
    list_filter = ('created_at', 'user')
    search_fields = ('content', 'user__username', 'post__title')
    raw_id_fields = ('post', 'user', 'parent')

    class Media:
        css = {
            'all': ('blog/css/admin.css',)
        }

    def content_truncated(self, obj):
        return obj.content[:60] + "..." if len(obj.content) > 60 else obj.content
    content_truncated.short_description = 'Izoh'

    def parent_status(self, obj):
        return "Reply" if obj.parent else "Main"
    parent_status.short_description = 'Turi'

@admin.register(Like)
class LikeAdmin(admin.ModelAdmin):
    list_display = ('user', 'post', 'created_at')
    list_filter = ('created_at', 'user')
    raw_id_fields = ('post', 'user')

    class Media:
        css = {
            'all': ('blog/css/admin.css',)
        }

@admin.register(Message)
class MessageAdmin(admin.ModelAdmin):
    list_display = ('sender', 'recipient', 'content_truncated', 'is_read', 'created_at')
    list_editable = ('is_read',)
    list_filter = ('is_read', 'created_at')
    search_fields = ('content', 'sender__username', 'recipient__username')
    raw_id_fields = ('sender', 'recipient')
    actions = ['mark_as_read', 'mark_as_unread']

    class Media:
        css = {
            'all': ('blog/css/admin.css',)
        }

    @admin.action(description='O\'qilgan deb belgilash')
    def mark_as_read(self, request, queryset):
        queryset.update(is_read=True)

    @admin.action(description='O\'qilmagan deb belgilash')
    def mark_as_unread(self, request, queryset):
        queryset.update(is_read=False)

    def content_truncated(self, obj):
        return obj.content[:50] + "..." if len(obj.content) > 50 else obj.content
    content_truncated.short_description = 'Xabar'

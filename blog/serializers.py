from django.db import models
from rest_framework import serializers
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from .models import Category, Post, Comment, Profile, Message

class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, validators=[validate_password])
    email = serializers.EmailField(required=True)

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'password')

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("This email is already registered.")
        return value

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password']
        )
        return user

class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = Profile
        fields = ('avatar', 'bio')

class UserDetailSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer()
    posts = serializers.SerializerMethodField()
    stats = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('id', 'username', 'email', 'profile', 'posts', 'stats')

    def get_posts(self, obj):
        # Optimization: Use prefetched posts if available
        posts = getattr(obj, 'prefetched_posts', Post.objects.filter(author=obj).select_related('author', 'author__profile', 'category').annotate(
            likes_annotate_count=models.Count('likes', distinct=True),
            is_liked_annotated=models.Value(False, output_field=models.BooleanField()) # Placeholder for list view
        ).order_by('-published_at'))
        return PostListSerializer(posts, many=True, context=self.context).data

    def get_stats(self, obj):
        # Already prefetched/annotated in viewset
        return {
            'posts_count': getattr(obj, 'posts_count', obj.posts.count()),
            'total_views': getattr(obj, 'total_views', obj.posts.aggregate(total_views=models.Sum('views_count'))['total_views'] or 0),
            'total_likes': getattr(obj, 'total_likes', obj.posts.aggregate(total_likes=models.Count('likes'))['total_likes'] or 0),
        }

class PublicUserDetailSerializer(serializers.ModelSerializer):
    profile = ProfileSerializer()
    posts = serializers.SerializerMethodField()
    stats = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ('id', 'username', 'profile', 'posts', 'stats')

    def get_posts(self, obj):
        posts = getattr(obj, 'prefetched_posts', Post.objects.filter(author=obj).select_related('author', 'author__profile', 'category').annotate(
            likes_annotate_count=models.Count('likes', distinct=True),
            is_liked_annotated=models.Value(False, output_field=models.BooleanField())
        ).order_by('-published_at'))
        return PostListSerializer(posts, many=True, context=self.context).data

    def get_stats(self, obj):
        return {
            'posts_count': getattr(obj, 'posts_count', obj.posts.count()),
            'total_views': getattr(obj, 'total_views', obj.posts.aggregate(total_views=models.Sum('views_count'))['total_views'] or 0),
            'total_likes': getattr(obj, 'total_likes', obj.posts.aggregate(total_likes=models.Count('likes'))['total_likes'] or 0),
            'comments_count': getattr(obj, 'comments_count', obj.comments.count())
        }

class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug']

class CommentSerializer(serializers.ModelSerializer):
    user = serializers.ReadOnlyField(source='user.username')
    user_avatar = serializers.SerializerMethodField()
    replies = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = ['id', 'user', 'user_id', 'user_avatar', 'content', 'created_at', 'parent', 'replies']

    def get_user_avatar(self, obj):
        # Optimization: Check if profile is already fetched to avoid N+1
        if hasattr(obj.user, 'profile') and obj.user.profile and obj.user.profile.avatar:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.user.profile.avatar.url)
            return obj.user.profile.avatar.url
        return None

    def get_replies(self, obj):
        # Already prefetched in viewset for retrieve action
        replies = getattr(obj, 'prefetched_replies', obj.replies.all())
        if replies:
            return CommentSerializer(replies, many=True, context=self.context).data
        return []

class PostListSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    author = serializers.ReadOnlyField(source='author.username')
    author_avatar = serializers.SerializerMethodField()
    likes_count = serializers.IntegerField(source='likes_annotate_count', read_only=True)
    is_liked = serializers.BooleanField(source='is_liked_annotated', read_only=True)

    class Meta:
        model = Post
        fields = ['id', 'title', 'slug', 'author', 'author_avatar', 'category', 'image', 'views_count', 'published_at', 'likes_count', 'is_liked']

    def get_author_avatar(self, obj):
        if hasattr(obj.author, 'profile') and obj.author.profile and obj.author.profile.avatar:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.author.profile.avatar.url)
            return obj.author.profile.avatar.url
        return None

class PostSerializer(serializers.ModelSerializer):
    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), source='category', write_only=True
    )
    author = serializers.ReadOnlyField(source='author.username')
    author_avatar = serializers.SerializerMethodField()
    comments = serializers.SerializerMethodField()
    likes_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = ['id', 'title', 'slug', 'author', 'author_avatar', 'category', 'category_id', 'content', 'image', 'views_count', 'dislikes_count', 'published_at', 'updated_at', 'comments', 'likes_count', 'is_liked']

    def get_author_avatar(self, obj):
        if hasattr(obj.author, 'profile') and obj.author.profile.avatar:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.author.profile.avatar.url)
            return obj.author.profile.avatar.url
        return None

    def get_comments(self, obj):
        comments = obj.comments.filter(parent=None).order_by('created_at')
        return CommentSerializer(comments, many=True, context=self.context).data

    def get_likes_count(self, obj):
        return getattr(obj, 'likes_annotate_count', obj.likes.count())

    def get_is_liked(self, obj):
        return getattr(obj, 'is_liked_annotated', False)

class MessageSerializer(serializers.ModelSerializer):
    sender_username = serializers.ReadOnlyField(source='sender.username')
    sender_avatar = serializers.SerializerMethodField()
    recipient_username = serializers.ReadOnlyField(source='recipient.username')
    recipient_avatar = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ['id', 'sender', 'sender_username', 'sender_avatar', 'recipient', 'recipient_username', 'recipient_avatar', 'content', 'is_read', 'created_at']
        read_only_fields = ['sender', 'created_at']

    def validate(self, data):
        if self.context['request'].user == data.get('recipient'):
            raise serializers.ValidationError("O'zingizga o'zingiz xabar yubora olmaysiz.")
        return data

    def get_sender_avatar(self, obj):
        if hasattr(obj.sender, 'profile') and obj.sender.profile.avatar:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.sender.profile.avatar.url)
            return obj.sender.profile.avatar.url
        return None

    def get_recipient_avatar(self, obj):
        if hasattr(obj.recipient, 'profile') and obj.recipient.profile.avatar:
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.recipient.profile.avatar.url)
            return obj.recipient.profile.avatar.url
        return None

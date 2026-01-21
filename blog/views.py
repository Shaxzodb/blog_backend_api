from rest_framework import viewsets, status, generics, permissions, filters, throttling
from rest_framework.decorators import action
from rest_framework.response import Response
from django.db import models
from .models import Category, Post, Comment, Like, Message, Profile
from .serializers import CategorySerializer, PostSerializer, CommentSerializer, UserSerializer, UserDetailSerializer, MessageSerializer, PublicUserDetailSerializer, PostListSerializer

class RegisterView(generics.CreateAPIView):
    serializer_class = UserSerializer
    permission_classes = [permissions.AllowAny]
    throttle_classes = [throttling.AnonRateThrottle]

class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Category.objects.all().annotate(posts_count=models.Count('posts'))
    serializer_class = CategorySerializer
    lookup_field = 'slug'
    pagination_class = None

class IsAuthorOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.author == request.user

class PostViewSet(viewsets.ModelViewSet):
    lookup_field = 'slug'
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsAuthorOrReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['title', 'content', 'category__name', 'category__slug', 'author__username']
    ordering_fields = ['published_at', 'views_count', 'likes_count']

    def get_serializer_class(self):
        if self.action == 'list':
            return PostListSerializer
        return PostSerializer

    def get_queryset(self):
        user = self.request.user
        
        # Base annotations
        queryset = Post.objects.all().select_related(
            'author', 'author__profile', 'category'
        ).annotate(
            likes_annotate_count=models.Count('likes', distinct=True)
        )

        # Optimize is_liked with a subquery (no extra per-object queries)
        if user.is_authenticated:
            is_liked_subquery = Like.objects.filter(post=models.OuterRef('pk'), user=user)
            queryset = queryset.annotate(is_liked_annotated=models.Exists(is_liked_subquery))
        else:
            queryset = queryset.annotate(is_liked_annotated=models.Value(False, output_field=models.BooleanField()))

        # Optimize comments prefetching with their own prefetch chain
        if self.action == 'retrieve':
            comment_prefetch = models.Prefetch(
                'comments',
                queryset=Comment.objects.filter(parent=None).select_related(
                    'user', 'user__profile'
                ).prefetch_related(
                    models.Prefetch(
                        'replies',
                        queryset=Comment.objects.select_related('user', 'user__profile')
                    )
                )
            )
            queryset = queryset.prefetch_related(comment_prefetch)

        # Apply filters
        category_slug = self.request.query_params.get('category')
        if category_slug:
            queryset = queryset.filter(category__slug=category_slug)
        
        return queryset.order_by('-published_at')

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def like(self, request, slug=None):
        post = self.get_object()
        user = request.user
        like, created = Like.objects.get_or_create(post=post, user=user)
        if not created:
            like.delete()
            return Response({'status': 'unliked'})
        return Response({'status': 'liked'})

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def comment(self, request, slug=None):
        post = self.get_object()
        serializer = CommentSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            parent_id = request.data.get('parent_id')
            parent = None
            if parent_id:
                try:
                    parent = Comment.objects.get(id=parent_id)
                except Comment.DoesNotExist:
                    pass
            serializer.save(user=request.user, post=post, parent=parent)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['get'])
    def trending(self, request):
        """Get trending posts based on views and likes count"""
        trending_posts = self.get_queryset().order_by('-views_count', '-likes_annotate_count')[:5]
        serializer = self.get_serializer(trending_posts, many=True)
        return Response(serializer.data)

class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserDetailSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

    def patch(self, request, *args, **kwargs):
        user = self.get_object()
        profile = user.profile
        
        if 'email' in request.data:
            user.email = request.data['email']
            user.save()
            
        if 'bio' in request.data:
            profile.bio = request.data['bio']
        if 'avatar' in request.FILES:
            profile.avatar = request.FILES['avatar']
        
        profile.save()
        return Response(UserDetailSerializer(user, context={'request': request}).data)

class DeleteAccountView(generics.DestroyAPIView):
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        return self.request.user

class PublicUserProfileView(generics.RetrieveAPIView):
    """Get public profile of any user by username"""
    serializer_class = PublicUserDetailSerializer
    permission_classes = [permissions.AllowAny]
    lookup_field = 'username'
    
    def get_queryset(self):
        from django.contrib.auth.models import User
        return User.objects.all().select_related('profile').annotate(
            posts_count=models.Count('posts', distinct=True),
            total_views=models.Sum('posts__views_count'),
            total_likes=models.Count('posts__likes', distinct=True),
            comments_count=models.Count('comments', distinct=True)
        ).prefetch_related(
            models.Prefetch(
                'posts',
                queryset=Post.objects.all().select_related('author', 'author__profile', 'category').annotate(
                    likes_annotate_count=models.Count('likes', distinct=True),
                    is_liked_annotated=models.Value(False, output_field=models.BooleanField())
                ).order_by('-published_at'),
                to_attr='prefetched_posts'
            )
        )

class MessageViewSet(viewsets.ModelViewSet):
    """ViewSet for user messages"""
    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    
    def get_queryset(self):
        user = self.request.user
        return Message.objects.filter(
            models.Q(sender=user) | models.Q(recipient=user)
        ).select_related(
            'sender', 'sender__profile', 
            'recipient', 'recipient__profile'
        ).order_by('-created_at')
    
    def perform_create(self, serializer):
        serializer.save(sender=self.request.user)
    
    @action(detail=False, methods=['get'])
    def inbox(self, request):
        """Get messages received by current user"""
        from .models import Message
        messages = Message.objects.filter(recipient=request.user).order_by('-created_at')
        serializer = self.get_serializer(messages, many=True)
        return Response(serializer.data)
    
    @action(detail=False, methods=['get'])
    def sent(self, request):
        """Get messages sent by current user"""
        from .models import Message
        messages = Message.objects.filter(sender=request.user).order_by('-created_at')
        serializer = self.get_serializer(messages, many=True)
        return Response(serializer.data)
    
    @action(detail=True, methods=['post'])
    def mark_read(self, request, pk=None):
        """Mark a message as read"""
        message = self.get_object()
        if message.recipient == request.user:
            message.is_read = True
            message.save()
            return Response({'status': 'message marked as read'})
        return Response({'error': 'not authorized'}, status=status.HTTP_403_FORBIDDEN)
    
    @action(detail=False, methods=['get'])
    def unread_count(self, request):
        """Get count of unread messages"""
        from .models import Message
        count = Message.objects.filter(recipient=request.user, is_read=False).count()
        return Response({'unread_count': count})
class IsCommentOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.user == request.user

class CommentViewSet(viewsets.ModelViewSet):
    """ViewSet for comments"""
    queryset = Comment.objects.all()
    serializer_class = CommentSerializer
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsCommentOwnerOrReadOnly]

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

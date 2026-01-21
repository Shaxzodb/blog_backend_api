import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from blog.models import Category, Post

if not Category.objects.exists():
    tech = Category.objects.create(name='Technology', slug='tech')
    lifestyle = Category.objects.create(name='Lifestyle', slug='lifestyle')
    
    Post.objects.create(
        title='Hello World',
        slug='hello-world',
        category=tech,
        content='This is the first post on our blog!'
    )
    Post.objects.create(
        title='My Daily Routine',
        slug='daily-routine',
        category=lifestyle,
        content='Wake up, code, sleep, repeat.'
    )
    print("Created sample data.")
else:
    print("Data already exists.")

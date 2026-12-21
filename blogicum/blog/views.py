from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.timezone import now
from django.views.decorators.http import require_POST

from .forms import CommentForm, PostForm, ProfileForm
from .models import Category, Comment, Post, User


def published():
    return Q(is_published=True, pub_date__lte=now(), category__is_published=True)


def posts():
    return Post.objects.select_related('author', 'category', 'location').annotate(
        comment_count=Count('comments')
    ).order_by('-pub_date', '-pk')


def get_post(request, post_id):
    condition = published()
    if request.user.is_authenticated:
        condition |= Q(author=request.user)
    return get_object_or_404(posts().filter(condition), pk=post_id)


def page(request, queryset):
    return Paginator(queryset, 10).get_page(request.GET.get('page'))


def index(request):
    return render(request, 'blog/index.html', {
        'page_obj': page(request, posts().filter(published())),
    })


def category_posts(request, category_slug):
    category = get_object_or_404(Category, slug=category_slug, is_published=True)
    return render(request, 'blog/category.html', {
        'category': category,
        'page_obj': page(request, posts().filter(published(), category=category)),
    })


def profile(request, username):
    owner = get_object_or_404(User, username=username)
    queryset = posts().filter(author=owner)
    if owner != request.user:
        queryset = queryset.filter(published())
    return render(request, 'blog/profile.html', {
        'profile': owner, 'page_obj': page(request, queryset),
    })


def form_data(request):
    return request.POST if request.method == 'POST' else None


@login_required
def edit_profile(request):
    form = ProfileForm(form_data(request), instance=request.user)
    if form.is_valid():
        return redirect('blog:profile', username=form.save().username)
    return render(request, 'blog/user.html', {'form': form})


def render_post(request, post, form):
    return render(request, 'blog/detail.html', {
        'post': post, 'form': form,
        'comments': post.comments.select_related('author'),
    })


def post_detail(request, post_id):
    return render_post(request, get_post(request, post_id), CommentForm())


@login_required
def create_post(request):
    form = PostForm(form_data(request), request.FILES or None)
    if form.is_valid():
        post = form.save(commit=False)
        post.author = request.user
        post.save()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def edit_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id)
    form = PostForm(form_data(request), request.FILES or None, instance=post)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id)
    return render(request, 'blog/create.html', {'form': form})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id)
    if request.user != post.author:
        return redirect('blog:post_detail', post_id)
    if request.method == 'POST':
        post.delete()
        return redirect('blog:profile', username=request.user.username)
    return render(request, 'blog/create.html', {'form': PostForm(instance=post)})


@login_required
@require_POST
def add_comment(request, post_id):
    post = get_post(request, post_id)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        return redirect('blog:post_detail', post_id)
    return render_post(request, post, form)


def owned_comment(request, post_id, comment_id):
    post = get_post(request, post_id)
    return get_object_or_404(Comment, post=post, pk=comment_id, author=request.user)


@login_required
def edit_comment(request, post_id, comment_id):
    comment = owned_comment(request, post_id, comment_id)
    form = CommentForm(form_data(request), instance=comment)
    if form.is_valid():
        form.save()
        return redirect('blog:post_detail', post_id)
    return render(request, 'blog/comment.html', {'comment': comment, 'form': form})


@login_required
def delete_comment(request, post_id, comment_id):
    comment = owned_comment(request, post_id, comment_id)
    if request.method == 'POST':
        comment.delete()
        return redirect('blog:post_detail', post_id)
    return render(request, 'blog/comment.html', {'comment': comment})


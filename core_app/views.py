from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import AuthenticationForm
from django.core.paginator import Paginator
from django.db.models import Avg, Q
from django.http import HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from .forms import AdForm, ReviewForm, UserRegisterForm
from .models import Ad, Banner, Category, City, Favorite, Review
from .serializers import AdSerializer

try:
    from rest_framework.decorators import api_view, permission_classes
    from rest_framework.permissions import IsAuthenticatedOrReadOnly
    from rest_framework.response import Response
    from rest_framework import status
except ImportError:  # pragma: no cover
    api_view = None
    permission_classes = None
    IsAuthenticatedOrReadOnly = None
    Response = None
    status = None


def _query_without_page(request):
    query = request.GET.copy()
    query.pop("page", None)
    return query.urlencode()


def _apply_sorting(queryset, sort_value):
    if sort_value == "cheap":
        return queryset.order_by("price", "-created_at")
    if sort_value == "expensive":
        return queryset.order_by("-price", "-created_at")
    return queryset.order_by("-created_at")


def register_view(request):
    if request.user.is_authenticated:
        return redirect("ad_list")

    if request.method == "POST":
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Аккаунт создан. Теперь вы можете войти.")
            return redirect("login")
    else:
        form = UserRegisterForm()

    return render(request, "register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("profile")

    if request.method == "POST":
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect("profile")
    else:
        form = AuthenticationForm()

    return render(request, "login.html", {"form": form})


def logout_view(request):
    logout(request)
    return redirect("ad_list")


@login_required
def profile_view(request):
    my_ads = Ad.objects.filter(author=request.user).order_by("-created_at")
    favorites = Favorite.objects.filter(user=request.user).select_related("ad")
    return render(request, "profile.html", {"my_ads": my_ads, "favorites": favorites})


def ad_list_view(request, slug=None):
    all_ads = Ad.objects.filter(is_moderated=True).select_related("category", "city", "author")

    if slug:
        all_ads = all_ads.filter(category__slug=slug)

    query = request.GET.get("q", "").strip()
    if query:
        all_ads = all_ads.filter(Q(title__icontains=query) | Q(description__icontains=query))

    sort = request.GET.get("sort")
    if sort == "free":
        all_ads = all_ads.filter(price=0)

    top_ads = _apply_sorting(all_ads.filter(is_top=True), sort)
    regular_ads = _apply_sorting(all_ads.filter(is_top=False), sort)
    page_obj = Paginator(regular_ads, 9).get_page(request.GET.get("page"))

    context = {
        "page_obj": page_obj,
        "top_ads": top_ads,
        "categories": Category.objects.all(),
        "banners": Banner.objects.filter(is_active=True),
        "current_category": slug,
        "query_params": _query_without_page(request),
    }
    return render(request, "ad_list.html", context)


def ad_detail_view(request, uuid):
    ad = get_object_or_404(Ad.objects.select_related("category", "city", "author"), uuid=uuid)
    reviews = ad.reviews.select_related("author").order_by("-created_at")
    is_favorite = request.user.is_authenticated and Favorite.objects.filter(user=request.user, ad=ad).exists()
    avg_rating = reviews.aggregate(avg=Avg("rating"))["avg"]
    user_review = reviews.filter(author=request.user).first() if request.user.is_authenticated else None

    return render(
        request,
        "ad_detail.html",
        {
            "ad": ad,
            "is_favorite": is_favorite,
            "reviews": reviews,
            "avg_rating": avg_rating,
            "user_review": user_review,
        },
    )


@login_required
def ad_create_view(request):
    if request.method == "POST":
        form = AdForm(request.POST, request.FILES)
        if form.is_valid():
            ad = form.save(commit=False)
            ad.author = request.user
            ad.is_moderated = False
            ad.save()
            messages.success(request, "Объявление отправлено на проверку.")
            return redirect("profile")
    else:
        form = AdForm()

    return render(request, "ad_form.html", {"form": form})


@login_required
def ad_update_view(request, uuid):
    ad = get_object_or_404(Ad, uuid=uuid)
    if ad.author != request.user:
        return HttpResponseForbidden("Доступ запрещен.")

    if request.method == "POST":
        form = AdForm(request.POST, request.FILES, instance=ad)
        if form.is_valid():
            form.save()
            messages.success(request, "Объявление обновлено.")
            return redirect("ad_detail", uuid=ad.uuid)
    else:
        form = AdForm(instance=ad)

    return render(request, "ad_form.html", {"form": form})


@login_required
def ad_delete_view(request, uuid):
    ad = get_object_or_404(Ad, uuid=uuid)
    if ad.author != request.user:
        return HttpResponseForbidden("Доступ запрещен.")

    if request.method == "POST":
        ad.delete()
        messages.success(request, "Объявление удалено.")
        return redirect("profile")

    return render(request, "ad_confirm_delete.html", {"ad": ad})


@login_required
def toggle_favorite(request, uuid):
    ad = get_object_or_404(Ad, uuid=uuid)
    favorite, created = Favorite.objects.get_or_create(user=request.user, ad=ad)
    if not created:
        favorite.delete()
    return redirect(request.META.get("HTTP_REFERER", "ad_list"))


@login_required
def add_review(request, uuid):
    ad = get_object_or_404(Ad.objects.select_related("author", "city"), uuid=uuid)
    if request.user == ad.author:
        messages.error(request, "Нельзя оставлять отзыв на собственное объявление.")
        return redirect("ad_detail", uuid=uuid)

    existing_review = Review.objects.filter(ad=ad, author=request.user).first()

    if request.method == "POST":
        form = ReviewForm(request.POST, instance=existing_review)
        if form.is_valid():
            review = form.save(commit=False)
            review.ad = ad
            review.author = request.user
            review.save()
            messages.success(request, "Отзыв сохранен.")
            return redirect("ad_detail", uuid=uuid)
    else:
        form = ReviewForm(instance=existing_review)

    avg_rating = ad.reviews.aggregate(avg=Avg("rating"))["avg"]
    return render(
        request,
        "add_review.html",
        {
            "ad": ad,
            "existing_review": existing_review,
            "avg_rating": avg_rating,
            "review_form": form,
        },
    )


@login_required
def delete_review(request, uuid):
    ad = get_object_or_404(Ad, uuid=uuid)
    review = get_object_or_404(Review, ad=ad, author=request.user)

    if request.method == "POST":
        review.delete()
        messages.success(request, "Отзыв удален.")
        return redirect("ad_detail", uuid=uuid)

    return render(request, "confirm_delete_review.html", {"review": review, "ad": ad})


if api_view is not None:

    @api_view(["GET", "POST"])
    @permission_classes([IsAuthenticatedOrReadOnly])
    def ad_api_view(request):
        if request.method == "GET":
            ads = (
                Ad.objects.filter(is_moderated=True)
                .select_related("category", "city", "author")
                .order_by("-is_top", "-created_at")
            )
            return Response(AdSerializer(ads, many=True).data)

        serializer = AdSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=status.HTTP_201_CREATED)

else:

    def ad_api_view(request):  # pragma: no cover
        if request.method == "GET":
            ads = (
                Ad.objects.filter(is_moderated=True)
                .select_related("category", "city", "author")
                .order_by("-is_top", "-created_at")
            )
            data = [
                {
                    "uuid": str(ad.uuid),
                    "title": ad.title,
                    "description": ad.description,
                    "price": ad.price,
                    "is_top": ad.is_top,
                    "is_moderated": ad.is_moderated,
                    "category": ad.category.name,
                    "category_id": ad.category_id,
                    "city": ad.city.name,
                    "city_id": ad.city_id,
                    "author": ad.author.username,
                    "created_at": ad.created_at.isoformat(),
                }
                for ad in ads
            ]
            return JsonResponse(data, safe=False)

        return JsonResponse({"detail": "REST framework is not installed."}, status=500)

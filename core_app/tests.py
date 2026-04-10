import json

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Ad, Category, City, Review


class CoreAppTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", password="pass12345")
        self.reviewer = User.objects.create_user(username="reviewer", password="pass12345")
        self.category = Category.objects.create(name="Авто")
        self.city = City.objects.create(name="Алматы")

    def create_ad(self, **kwargs):
        defaults = {
            "author": self.owner,
            "category": self.category,
            "city": self.city,
            "title": "Test ad",
            "description": "Description",
            "price": 1000,
            "is_moderated": True,
        }
        defaults.update(kwargs)
        return Ad.objects.create(**defaults)

    def test_top_ads_are_separated_from_regular_ads(self):
        top_ad = self.create_ad(title="VIP ad", is_top=True)
        regular_ad = self.create_ad(title="Regular ad", is_top=False)

        response = self.client.get(reverse("ad_list"))

        self.assertEqual(response.status_code, 200)
        self.assertIn(top_ad, list(response.context["top_ads"]))
        self.assertIn(regular_ad, list(response.context["page_obj"].object_list))
        self.assertNotIn(top_ad, list(response.context["page_obj"].object_list))

    def test_user_cannot_review_own_ad(self):
        ad = self.create_ad()
        self.client.login(username="owner", password="pass12345")

        response = self.client.post(reverse("add_review", kwargs={"uuid": ad.uuid}), {"rating": 5, "comment": "self"})

        self.assertRedirects(response, reverse("ad_detail", kwargs={"uuid": ad.uuid}))
        self.assertFalse(Review.objects.filter(ad=ad, author=self.owner).exists())

    def test_authenticated_user_can_create_ad_via_api(self):
        self.client.login(username="reviewer", password="pass12345")

        response = self.client.post(
            reverse("api_ads"),
            data=json.dumps(
                {
                    "category_id": self.category.id,
                    "city_id": self.city.id,
                    "title": "API ad",
                    "description": "Created from api",
                    "price": 500,
                }
            ),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201)
        created = Ad.objects.get(title="API ad")
        self.assertEqual(created.author, self.reviewer)
        self.assertFalse(created.is_moderated)

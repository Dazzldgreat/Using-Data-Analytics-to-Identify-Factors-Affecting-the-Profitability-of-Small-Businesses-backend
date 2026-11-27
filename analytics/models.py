from django.db import models


class Organization(models.Model):
    """An anonymous workspace. Each browser gets its own one automatically (no sign-up needed)."""

    name = models.CharField(max_length=120, default="My organization")
    sector = models.CharField(max_length=80, blank=True)
    location = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Business(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="businesses")
    name = models.CharField(max_length=120, blank=True)
    industry = models.CharField(max_length=80, default="Other")
    revenue = models.DecimalField(max_digits=18, decimal_places=2)
    expenses = models.DecimalField(max_digits=18, decimal_places=2)
    marketing_spend = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    employees = models.PositiveIntegerField(default=0)
    business_age = models.FloatField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.name or f"Business {self.pk}"

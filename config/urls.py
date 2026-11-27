from django.urls import path, re_path

from analytics import views

urlpatterns = [
    path("api/workspace/", views.workspace_view, name="workspace"),
    path("api/assess/", views.assess_view, name="assess"),
    path("api/analytics/", views.analytics_data, name="analytics"),
    path("api/upload/", views.upload_dataset, name="upload-dataset"),
    path("api/sample/", views.load_sample_view, name="load-sample"),
    path("api/businesses/", views.create_business_view, name="create-business"),
    path("api/businesses/clear/", views.clear_businesses_view, name="clear-businesses"),
    path("api/businesses/<int:business_id>/", views.business_detail_view, name="business-detail"),
    re_path(r"^(?!api/)(?P<path>.*)$", views.frontend_view, name="frontend"),
]

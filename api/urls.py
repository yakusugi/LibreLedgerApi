from django.urls import path
from . import views

urlpatterns = [
    # Group registration (no auth)
    path('groups/register/', views.RegisterGroupView.as_view()),

    # Seat info
    path('groups/<str:group_id>/seats/', views.GroupSeatsView.as_view()),

    # Member management
    path('groups/<str:group_id>/members/', views.GroupMembersView.as_view()),
    path('groups/<str:group_id>/members/<str:uid>/', views.GroupMemberDetailView.as_view()),

    # Purchase verification
    path('purchases/verify/', views.VerifyPurchaseView.as_view()),

    # Factory reset (delete group — must be last to avoid shadowing sub-paths)
    path('groups/<str:group_id>/', views.DeleteGroupView.as_view()),
]

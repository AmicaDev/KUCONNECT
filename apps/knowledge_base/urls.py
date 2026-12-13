from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

app_name = "knowledge"

router = DefaultRouter()
router.register("faqs", views.FAQViewSet, basename="faq")
router.register("articles", views.ArticleViewSet, basename="article")
router.register("categories", views.CategoryViewSet, basename="category")
router.register("sources", views.SourceViewSet, basename="source")
router.register("gaps", views.GapViewSet, basename="gap")
router.register("generated-faqs", views.GeneratedFAQViewSet, basename="generated-faq")
router.register("community", views.CommunityContributionViewSet, basename="community-contribution")

urlpatterns = [
    path("search/", views.SearchView.as_view(), name="search"),
    path("documents/", views.DocumentListView.as_view(), name="document-list"),
    path("documents/upload/", views.DocumentUploadView.as_view(), name="document-upload"),
    path("documents/<uuid:public_id>/generate-faqs/", views.GenerateFAQsFromDocView.as_view(), name="doc-generate-faqs"),
    path("rag-documents/", views.RagDocumentManageView.as_view(), name="rag-document-list"),
    path("rag-documents/reindex-all/", views.RagReindexAllView.as_view(), name="rag-document-reindex-all"),
    path("rag-documents/<int:pk>/", views.RagDocumentManageView.as_view(), name="rag-document-detail"),
    path("rag-documents/<int:pk>/generate-quiz-bank/", views.RagGenerateQuizBankView.as_view(), name="rag-generate-quiz"),
    path("rag-documents/<int:pk>/rollback/", views.RagDocumentRollbackView.as_view(), name="rag-document-rollback"),
    path("unanswered-clusters/", views.UnansweredClusterView.as_view(), name="unanswered-clusters"),
    path("unanswered-clusters/promote/", views.UnansweredClusterView.as_view(), name="unanswered-clusters-promote"),
    path("sandbox-test/", views.BotAnswerSandboxView.as_view(), name="sandbox-test"),
    path("analytics/", views.KnowledgeAnalyticsView.as_view(), name="kb-analytics"),
    path("public/categories/", views.PublicCategoryList.as_view(), name="public-categories"),
    path("public/faqs/", views.PublicFAQList.as_view(), name="public-faqs"),
    path("public/faqs/<uuid:public_id>/", views.PublicFAQDetail.as_view(), name="public-faq"),
    path("public/articles/", views.PublicArticleList.as_view(), name="public-articles"),
    path("public/articles/<slug:slug>/", views.PublicArticleDetail.as_view(), name="public-article"),
    path("", include(router.urls)),
]

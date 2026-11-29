from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse
from django.views import View
from django.views.generic import CreateView
from .base import BaseUpdateView, parse_journal_date
from django.shortcuts import render, get_object_or_404, redirect
from journal.models import Journal, Reflection
from journal.forms import ReflectionForm

class CreateReflectionView(LoginRequiredMixin, CreateView):
    model = Reflection
    form_class = ReflectionForm
    template_name = "journal/create_reflection.html"

    def dispatch(self, request, *args, **kwargs):
        self.journal_date = parse_journal_date(
            int(kwargs["year"]),
            int(kwargs["month"]),
            int(kwargs["day"]),
        )
        self.journal = get_object_or_404(
            Journal,
            user=request.user,
            date=self.journal_date
        )
        # 既にReflectionが存在する場合は編集画面にリダイレクト
        existing = self.journal.reflection.first()
        if existing:
            return redirect(
                "journal:update_reflection",
                pk=existing.pk
            )
        return super().dispatch(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["journal"] = self.journal
        context["cancel_url"] = reverse(
        "journal:journal_over",
        kwargs={
            "year": self.journal_date.year,
            "month": self.journal_date.month,
            "day": self.journal_date.day,
            }
        )
        return context

    def form_valid(self, form):
        form.instance.journal = self.journal
        return super().form_valid(form)

    def get_success_url(self):
        return reverse(
            "journal:journal_over",
            kwargs={
                "year": self.journal_date.year,
                "month": self.journal_date.month,
                "day": self.journal_date.day,
            }
        )
    
class UpdateReflectionView(BaseUpdateView):
    model = Reflection
    form_class = ReflectionForm
    title = "振り返り編集"
    template_name = "journal/update_reflection.html"
    feature = "reflection"

    def get_success_url(self):
        # journal が None の場合は安全にホームに戻す
        journal = getattr(self.object, 'journal', None)
        if journal:
            return reverse(
                "journal:journal_over",
                kwargs={
                    "year": journal.date.year,
                    "month": journal.date.month,
                    "day": journal.date.day,
                }
            )
        else:
            return reverse("journal:home")
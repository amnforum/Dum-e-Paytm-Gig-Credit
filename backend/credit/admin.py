from django.contrib import admin

from credit.models import Debit, IncomeProfile, Loan, LoanApplication, PartnerSettings, Payment, Review, Worker


@admin.register(Worker)
class WorkerAdmin(admin.ModelAdmin):
    list_display = ["user", "city", "balance"]


@admin.register(IncomeProfile)
class IncomeProfileAdmin(admin.ModelAdmin):
    list_display = ["worker", "monthly_income", "safe_limit", "repay_chance", "checked_at"]


@admin.register(LoanApplication)
class LoanApplicationAdmin(admin.ModelAdmin):
    list_display = ["worker", "amount", "decision", "counter_offer", "created_at"]
    list_filter = ["decision"]


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ["worker", "amount", "due", "remaining", "created_at"]


@admin.register(Debit)
class DebitAdmin(admin.ModelAdmin):
    list_display = ["loan", "day", "income", "amount", "status", "remaining"]
    list_filter = ["status"]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["worker", "date", "party", "amount", "origin", "bank_confirmed"]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ["debit", "verdict", "reviewer", "reviewed_at"]
    list_filter = ["verdict"]


admin.site.register(PartnerSettings)

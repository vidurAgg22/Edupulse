"""
core/admin.py  –  Django Admin Panel Configuration
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from django.db.models import Count, Avg
from .models import Profile, Batch, Subject, Result, AuditLog, Notification


class ProfileInline(admin.StackedInline):
    model      = Profile
    can_delete = False
    fields     = ('role', 'department', 'phone')


class UserAdmin(BaseUserAdmin):
    inlines      = (ProfileInline,)
    list_display = ('username', 'email', 'get_role', 'first_name', 'last_name', 'is_active')
    list_filter  = ('profile__role', 'is_active', 'is_staff')
    search_fields= ('username', 'email', 'first_name', 'last_name')

    def get_role(self, obj):
        try:
            return obj.profile.get_role_display()
        except Profile.DoesNotExist:
            return '—'
    get_role.short_description = 'Role'


admin.site.unregister(User)
admin.site.register(User, UserAdmin)


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display  = ('user', 'role', 'department', 'phone')
    list_filter   = ('role', 'department')
    search_fields = ('user__username', 'user__email')
    raw_id_fields = ('user',)


@admin.register(Batch)
class BatchAdmin(admin.ModelAdmin):
    list_display = ('name', 'department', 'start_year', 'end_year', 'subject_count')
    list_filter  = ('department',)
    search_fields= ('name',)
    ordering     = ('-start_year',)

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_subject_count=Count('subjects'))

    def subject_count(self, obj):
        return obj._subject_count
    subject_count.short_description = 'Subjects'
    subject_count.admin_order_field = '_subject_count'


@admin.register(Subject)
class SubjectAdmin(admin.ModelAdmin):
    list_display  = ('code', 'name', 'semester', 'batch', 'faculty', 'result_count')
    list_filter   = ('semester', 'batch', 'faculty')
    search_fields = ('code', 'name')
    raw_id_fields = ('faculty',)
    ordering      = ('semester', 'code')

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_result_count=Count('results'))

    def result_count(self, obj):
        return obj._result_count
    result_count.short_description = 'Results'
    result_count.admin_order_field = '_result_count'


@admin.register(Result)
class ResultAdmin(admin.ModelAdmin):
    list_display    = ('student', 'subject', 'marks_obtained', 'max_marks',
                       'percentage_display', 'grade', 'exam_date', 'uploaded_by')
    list_filter     = ('grade', 'subject__semester', 'subject__batch', 'exam_date')
    search_fields   = ('student__username', 'student__first_name', 'subject__code')
    readonly_fields = ('grade', 'uploaded_at')
    raw_id_fields   = ('student', 'subject', 'uploaded_by')
    date_hierarchy  = 'exam_date'
    ordering        = ('-exam_date',)
    list_per_page   = 50

    def percentage_display(self, obj):
        return f"{obj.percentage}%"
    percentage_display.short_description = 'Percentage'

    def save_model(self, request, obj, form, change):
        if not change:
            obj.uploaded_by = request.user
        super().save_model(request, obj, form, change)


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display  = ('user', 'action', 'detail', 'ip_address', 'timestamp')
    list_filter   = ('action',)
    search_fields = ('user__username', 'detail')
    readonly_fields = ('user', 'action', 'detail', 'ip_address', 'timestamp')
    ordering      = ('-timestamp',)

    def has_add_permission(self, request):
        return False  # Audit logs are auto-generated only

    def has_change_permission(self, request, obj=None):
        return False  # Read-only


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display  = ('__str__', 'is_read', 'created_at')
    list_filter   = ('is_read',)
    search_fields = ('user__username', 'message')
    readonly_fields = ('created_at',)


admin.site.site_header  = 'EduPulse Administration'
admin.site.site_title   = 'EduPulse Admin'
admin.site.index_title  = 'Academic Performance Intelligence Platform'

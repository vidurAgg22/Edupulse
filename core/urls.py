"""core/urls.py — All 58 EduPulse URL Routes"""
from django.urls import path
from core import views

urlpatterns = [
    # ── Auth ──────────────────────────────────────────────────────────────
    path('',                    views.landing_page,     name='home'),
    path('login/',              views.login_view,       name='login'),
    path('logout/',             views.logout_view,      name='logout'),
    path('dashboard/',          views.dashboard_router, name='dashboard'),
    path('forgot-password/',    views.forgot_password,  name='forgot_password'),
    path('reset-password/<uidb64>/<token>/', views.reset_password, name='reset_password'),

    # ── Landing page ───────────────────────────────────────────────────────
    path('about/',              views.landing_page,     name='landing'),

    # ── Shared (all roles) ─────────────────────────────────────────────────
    path('profile/',            views.my_profile,       name='my_profile'),
    path('result-slip/',        views.result_slip,      name='result_slip'),

    # ── Notifications ─────────────────────────────────────────────────────
    path('api/notifications/',          views.api_notifications,      name='api_notifications'),
    path('api/notifications/read/',     views.mark_notifications_read,name='mark_notif_read'),
    path('api/check-default-pw/',        views.check_default_pw,       name='check_default_pw'),

    # ── Admin ─────────────────────────────────────────────────────────────
    path('admin-panel/',                views.admin_dashboard,  name='admin_dashboard'),
    path('admin-panel/settings/',       views.admin_settings,   name='admin_settings'),
    path('admin-panel/leaderboard/',    views.leaderboard,      name='leaderboard'),
    path('admin-panel/audit-log/',      views.audit_log_view,   name='audit_log'),
    path('admin-panel/toppers/',        views.subject_toppers,  name='subject_toppers'),

    path('admin-panel/users/',                      views.user_list,   name='user_list'),
    path('admin-panel/users/new/',                  views.create_user, name='create_user'),
    path('admin-panel/users/<int:user_id>/edit/',   views.edit_user,   name='edit_user'),
    path('admin-panel/users/<int:user_id>/delete/', views.delete_user, name='delete_user'),

    path('admin-panel/batches/',                       views.batch_list,   name='batch_list'),
    path('admin-panel/batches/new/',                   views.create_batch, name='create_batch'),
    path('admin-panel/batches/<int:batch_id>/edit/',   views.edit_batch,   name='edit_batch'),
    path('admin-panel/batches/<int:batch_id>/delete/', views.delete_batch, name='delete_batch'),

    path('admin-panel/subjects/',                         views.subject_list,   name='subject_list'),
    path('admin-panel/subjects/new/',                     views.create_subject, name='create_subject'),
    path('admin-panel/subjects/<int:subject_id>/edit/',   views.edit_subject,   name='edit_subject'),
    path('admin-panel/subjects/<int:subject_id>/delete/', views.delete_subject, name='delete_subject'),

    path('admin-panel/results/',                         views.result_list,         name='result_list'),
    path('admin-panel/results/add/',                     views.add_result,          name='add_result'),
    path('admin-panel/results/bulk-delete/',             views.bulk_delete_results, name='bulk_delete_results'),
    path('admin-panel/results/<int:result_id>/edit/',    views.edit_result,         name='edit_result'),
    path('admin-panel/results/<int:result_id>/delete/',  views.delete_result,       name='delete_result'),

    path('admin-panel/upload/',             views.upload_results,      name='upload_results'),
    path('admin-panel/upload/sample-csv/', views.download_sample_csv,  name='download_sample_csv'),
    path('admin-panel/upload/sample-xlsx/',views.download_sample_xlsx, name='download_sample_xlsx'),
    path('admin-panel/export/csv/',         views.export_results_csv,  name='export_csv'),
    path('admin-panel/export/xlsx/',        views.export_results_xlsx, name='export_xlsx'),
    path('admin-panel/export/pdf/',         views.export_results_pdf,  name='export_pdf'),

    # ── Faculty ───────────────────────────────────────────────────────────
    path('faculty/',                          views.faculty_dashboard,      name='faculty_dashboard'),
    path('faculty/export/csv/',               views.faculty_export_csv,     name='faculty_export_csv'),
    path('faculty/subject/<int:subject_id>/', views.faculty_subject_detail, name='faculty_subject_detail'),

    # ── HOD ───────────────────────────────────────────────────────────────
    path('hod/',                              views.hod_dashboard,      name='hod_dashboard'),
    path('hod/subject/<int:subject_id>/',     views.hod_subject_detail, name='hod_subject_detail'),

    # ── Student ───────────────────────────────────────────────────────────
    path('student/',                          views.student_dashboard,  name='student_dashboard'),

    # ── Chart JSON API ────────────────────────────────────────────────────
    path('api/charts/pass-fail/',           views.api_pass_fail,           name='api_pass_fail'),
    path('api/charts/semester-trend/',      views.api_semester_trend,      name='api_semester_trend'),
    path('api/charts/subject-comparison/',  views.api_subject_comparison,  name='api_subject_comparison'),
    path('api/charts/grade-distribution/',  views.api_grade_distribution,  name='api_grade_distribution'),
    path('api/charts/student-scatter/',     views.api_student_scatter,     name='api_student_scatter'),
    path('api/charts/summary-stats/',       views.api_summary_stats,       name='api_summary_stats'),
    path('api/subjects-by-semester/',       views.api_subjects_by_semester,name='api_subjects'),
    path('api/batches/',                    views.api_batches,             name='api_batches'),
]

from core.views.auth_views    import (
    login_view, logout_view, dashboard_router,
    error_403, error_404, forgot_password, reset_password, landing_page,
)
from core.views.shared_views  import (
    my_profile, result_slip, api_notifications, mark_notifications_read,
    check_default_pw,
)
from core.views.admin_views   import (
    admin_dashboard, admin_settings, leaderboard,
    audit_log_view, subject_toppers,
    user_list, create_user, edit_user, delete_user,
    batch_list, create_batch, edit_batch, delete_batch,
    subject_list, create_subject, edit_subject, delete_subject,
    upload_results, download_sample_csv, download_sample_xlsx,
    export_results_csv, export_results_xlsx, export_results_pdf,
    result_list, add_result, edit_result, delete_result, bulk_delete_results,
)
from core.views.faculty_views import faculty_dashboard, faculty_export_csv, faculty_subject_detail
from core.views.hod_views     import hod_dashboard, hod_subject_detail
from core.views.student_views import student_dashboard
from core.views.chart_api     import (
    api_pass_fail, api_semester_trend, api_subject_comparison,
    api_grade_distribution, api_student_scatter,
    api_subjects_by_semester, api_batches, api_summary_stats,
)

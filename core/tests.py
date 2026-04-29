"""
core/tests.py  –  EduPulse Test Suite
Run with:  python manage.py test core -v 2

Covers:
  - Model grade computation (all 7 grade bands)
  - Model properties (percentage, grade_color)
  - UniqueConstraint enforcement
  - RBAC decorator enforcement (each role)
  - Login / logout / dashboard routing
  - Admin CRUD (user, batch, subject)
  - CSV upload validation pipeline
  - Chart API JSON endpoints
  - Student data isolation
"""

from decimal import Decimal
from datetime import date

from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User

from core.models import Profile, Batch, Subject, Result


# ─────────────────────────────────────────────────────────────────────────────
# Helpers
# ─────────────────────────────────────────────────────────────────────────────
def make_user(username, role, password='pass1234'):
    u = User.objects.create_user(username, email=f'{username}@test.com', password=password)
    Profile.objects.create(user=u, role=role, department='CSE')
    return u


def make_batch(name='Test Batch 2022-2026'):
    return Batch.objects.create(name=name, department='CSE', start_year=2022, end_year=2026)


def make_subject(batch, faculty, code='CS999', semester=1):
    return Subject.objects.create(name='Test Subject', code=code,
                                   semester=semester, faculty=faculty, batch=batch)


def make_result(student, subject, marks=75, max_marks=100, exam_date=None):
    return Result.objects.create(
        student=student, subject=subject,
        marks_obtained=Decimal(str(marks)),
        max_marks=Decimal(str(max_marks)),
        exam_date=exam_date or date(2024, 11, 15)
    )


# ─────────────────────────────────────────────────────────────────────────────
# 1. Model Tests
# ─────────────────────────────────────────────────────────────────────────────
class ResultModelTest(TestCase):
    """Tests for the Result model: grade computation, properties, constraints."""

    def setUp(self):
        self.admin   = make_user('adm', 'admin')
        self.faculty = make_user('fac', 'faculty')
        self.student = make_user('stu', 'student')
        self.batch   = make_batch()
        self.subject = make_subject(self.batch, self.faculty)

    def _grade_for(self, marks, max_marks=100):
        r = Result(marks_obtained=Decimal(str(marks)),
                   max_marks=Decimal(str(max_marks)))
        return r.compute_grade

    def test_grade_O(self):
        self.assertEqual(self._grade_for(95), 'O')

    def test_grade_Aplus(self):
        self.assertEqual(self._grade_for(82), 'A+')

    def test_grade_A(self):
        self.assertEqual(self._grade_for(72), 'A')

    def test_grade_Bplus(self):
        self.assertEqual(self._grade_for(62), 'B+')

    def test_grade_B(self):
        self.assertEqual(self._grade_for(52), 'B')

    def test_grade_C(self):
        self.assertEqual(self._grade_for(42), 'C')

    def test_grade_F(self):
        self.assertEqual(self._grade_for(35), 'F')

    def test_grade_boundary_90(self):
        self.assertEqual(self._grade_for(90), 'O')

    def test_grade_boundary_40(self):
        self.assertEqual(self._grade_for(40), 'C')

    def test_grade_boundary_39(self):
        self.assertEqual(self._grade_for(39), 'F')

    def test_percentage_property(self):
        r = Result(marks_obtained=Decimal('75'), max_marks=Decimal('100'))
        self.assertEqual(r.percentage, 75.0)

    def test_percentage_non_100_max(self):
        r = Result(marks_obtained=Decimal('40'), max_marks=Decimal('50'))
        self.assertEqual(r.percentage, 80.0)

    def test_grade_auto_saved(self):
        r = make_result(self.student, self.subject, marks=85)
        self.assertEqual(r.grade, 'A+')
        r_db = Result.objects.get(pk=r.pk)
        self.assertEqual(r_db.grade, 'A+')

    def test_grade_color_pass(self):
        r = make_result(self.student, self.subject, marks=90)
        self.assertEqual(r.grade_color, 'success')

    def test_grade_color_fail(self):
        r = make_result(self.student, self.subject, marks=30)
        self.assertEqual(r.grade_color, 'danger')

    def test_unique_constraint(self):
        from django.db import IntegrityError
        make_result(self.student, self.subject, marks=70, exam_date=date(2024, 11, 15))
        with self.assertRaises(Exception):
            make_result(self.student, self.subject, marks=80, exam_date=date(2024, 11, 15))

    def test_different_dates_allowed(self):
        make_result(self.student, self.subject, marks=70, exam_date=date(2024, 4, 1))
        make_result(self.student, self.subject, marks=80, exam_date=date(2024, 11, 1))
        self.assertEqual(Result.objects.filter(student=self.student).count(), 2)

    def test_str_representation(self):
        r = make_result(self.student, self.subject, marks=75)
        self.assertIn('stu', str(r))
        self.assertIn('CS999', str(r))


class ProfileModelTest(TestCase):
    def test_profile_str(self):
        u = make_user('testuser', 'faculty')
        self.assertIn('testuser', str(u.profile))

    def test_cascade_delete(self):
        u = make_user('delme', 'student')
        uid = u.id
        u.delete()
        self.assertFalse(Profile.objects.filter(user_id=uid).exists())


# ─────────────────────────────────────────────────────────────────────────────
# 2. Authentication Tests
# ─────────────────────────────────────────────────────────────────────────────
class AuthTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('admin_t', 'admin', 'pass1234')
        self.student = make_user('stu_t',   'student', 'pass1234')

    def test_login_page_loads(self):
        r = self.client.get(reverse('login'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'EduPulse')

    def test_login_success_admin(self):
        r = self.client.post(reverse('login'), {'username': 'admin_t', 'password': 'pass1234'})
        self.assertRedirects(r, reverse('dashboard'), fetch_redirect_response=False)

    def test_login_bad_password(self):
        r = self.client.post(reverse('login'), {'username': 'admin_t', 'password': 'wrong'})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Invalid')

    def test_dashboard_router_admin(self):
        self.client.login(username='admin_t', password='pass1234')
        r = self.client.get(reverse('dashboard'))
        self.assertRedirects(r, reverse('admin_dashboard'), fetch_redirect_response=False)

    def test_dashboard_router_student(self):
        self.client.login(username='stu_t', password='pass1234')
        r = self.client.get(reverse('dashboard'))
        self.assertRedirects(r, reverse('student_dashboard'), fetch_redirect_response=False)

    def test_logout(self):
        self.client.login(username='admin_t', password='pass1234')
        r = self.client.get(reverse('logout'))
        self.assertRedirects(r, reverse('login'), fetch_redirect_response=False)

    def test_protected_view_redirects_anonymous(self):
        r = self.client.get(reverse('admin_dashboard'))
        self.assertRedirects(r, '/login/?next=/admin-panel/', fetch_redirect_response=False)


# ─────────────────────────────────────────────────────────────────────────────
# 3. RBAC Tests
# ─────────────────────────────────────────────────────────────────────────────
class RBACTest(TestCase):
    """Ensures each role can only access their own views (403 otherwise)."""

    def setUp(self):
        self.admin   = make_user('rbac_admin',   'admin')
        self.faculty = make_user('rbac_faculty', 'faculty')
        self.hod     = make_user('rbac_hod',     'hod')
        self.student = make_user('rbac_student', 'student')
        self.client  = Client()

    def _login(self, user):
        self.client.force_login(user)

    def test_admin_can_access_admin_dashboard(self):
        self._login(self.admin)
        r = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(r.status_code, 200)

    def test_student_cannot_access_admin_dashboard(self):
        self._login(self.student)
        r = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(r.status_code, 403)

    def test_faculty_cannot_access_admin_dashboard(self):
        self._login(self.faculty)
        r = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(r.status_code, 403)

    def test_hod_cannot_access_admin_dashboard(self):
        self._login(self.hod)
        r = self.client.get(reverse('admin_dashboard'))
        self.assertEqual(r.status_code, 403)

    def test_faculty_can_access_faculty_dashboard(self):
        self._login(self.faculty)
        r = self.client.get(reverse('faculty_dashboard'))
        self.assertEqual(r.status_code, 200)

    def test_student_cannot_access_faculty_dashboard(self):
        self._login(self.student)
        r = self.client.get(reverse('faculty_dashboard'))
        self.assertEqual(r.status_code, 403)

    def test_hod_can_access_hod_dashboard(self):
        self._login(self.hod)
        r = self.client.get(reverse('hod_dashboard'))
        self.assertEqual(r.status_code, 200)

    def test_student_cannot_access_hod_dashboard(self):
        self._login(self.student)
        r = self.client.get(reverse('hod_dashboard'))
        self.assertEqual(r.status_code, 403)

    def test_student_can_access_student_dashboard(self):
        self._login(self.student)
        r = self.client.get(reverse('student_dashboard'))
        self.assertEqual(r.status_code, 200)

    def test_faculty_cannot_access_student_dashboard(self):
        self._login(self.faculty)
        r = self.client.get(reverse('student_dashboard'))
        self.assertEqual(r.status_code, 403)


# ─────────────────────────────────────────────────────────────────────────────
# 4. Admin CRUD Tests
# ─────────────────────────────────────────────────────────────────────────────
class AdminCRUDTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.admin  = make_user('crud_admin', 'admin')
        self.client.force_login(self.admin)

    def test_create_user(self):
        r = self.client.post(reverse('create_user'), {
            'username': 'newstudent', 'email': 'ns@test.com',
            'password': 'pass1234', 'role': 'student',
            'first_name': 'New', 'last_name': 'Student',
            'department': 'CSE', 'phone': '',
        })
        self.assertEqual(r.status_code, 302)
        self.assertTrue(User.objects.filter(username='newstudent').exists())
        self.assertEqual(User.objects.get(username='newstudent').profile.role, 'student')

    def test_create_batch(self):
        r = self.client.post(reverse('create_batch'), {
            'name': 'ECE 2023-2027', 'department': 'ECE',
            'start_year': 2023, 'end_year': 2027,
        })
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Batch.objects.filter(name='ECE 2023-2027').exists())

    def test_create_subject(self):
        fac   = make_user('fac_sub', 'faculty')
        batch = make_batch('SubjectBatch')
        r = self.client.post(reverse('create_subject'), {
            'name': 'Algorithms', 'code': 'CS500',
            'semester': 3, 'batch': batch.id, 'faculty': fac.id,
        })
        self.assertEqual(r.status_code, 302)
        self.assertTrue(Subject.objects.filter(code='CS500').exists())

    def test_delete_user(self):
        victim = make_user('victim', 'student')
        r = self.client.post(reverse('delete_user', args=[victim.id]))
        self.assertEqual(r.status_code, 302)
        self.assertFalse(User.objects.filter(username='victim').exists())

    def test_user_list_page(self):
        r = self.client.get(reverse('user_list'))
        self.assertEqual(r.status_code, 200)

    def test_batch_list_page(self):
        r = self.client.get(reverse('batch_list'))
        self.assertEqual(r.status_code, 200)

    def test_result_list_page(self):
        r = self.client.get(reverse('result_list'))
        self.assertEqual(r.status_code, 200)

    def test_upload_page_loads(self):
        r = self.client.get(reverse('upload_results'))
        self.assertEqual(r.status_code, 200)


# ─────────────────────────────────────────────────────────────────────────────
# 5. CSV Upload Validation Tests
# ─────────────────────────────────────────────────────────────────────────────
class CSVUploadTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('up_admin',   'admin')
        self.student = make_user('up_student', 'student')
        self.faculty = make_user('up_faculty', 'faculty')
        self.batch   = make_batch('Upload Batch')
        self.subject = make_subject(self.batch, self.faculty, code='CS111')
        self.client.force_login(self.admin)

    def _upload(self, content, filename='test.csv'):
        from django.core.files.uploadedfile import SimpleUploadedFile
        f = SimpleUploadedFile(filename, content.encode('utf-8'), content_type='text/csv')
        return self.client.post(reverse('upload_results'), {'result_file': f})

    def test_valid_csv_shows_preview(self):
        csv_content = (
            'username,subject_code,marks_obtained,max_marks,exam_date\n'
            'up_student,CS111,78,100,2024-11-15\n'
        )
        r = self._upload(csv_content)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, '1')   # 1 valid record

    def test_invalid_student_shows_error(self):
        csv_content = (
            'username,subject_code,marks_obtained,max_marks,exam_date\n'
            'nonexistent_user,CS111,78,100,2024-11-15\n'
        )
        r = self._upload(csv_content)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'not found')

    def test_marks_exceed_max_shows_error(self):
        csv_content = (
            'username,subject_code,marks_obtained,max_marks,exam_date\n'
            'up_student,CS111,110,100,2024-11-15\n'
        )
        r = self._upload(csv_content)
        self.assertContains(r, 'max_marks')

    def test_bad_date_shows_error(self):
        csv_content = (
            'username,subject_code,marks_obtained,max_marks,exam_date\n'
            'up_student,CS111,75,100,not-a-date\n'
        )
        r = self._upload(csv_content)
        self.assertContains(r, 'date')

    def test_missing_column_shows_error(self):
        csv_content = 'username,marks_obtained\nup_student,75\n'
        r = self._upload(csv_content)
        self.assertContains(r, 'Missing')

    def test_confirmed_upload_saves_records(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        # First pass: validate
        csv_content = (
            'username,subject_code,marks_obtained,max_marks,exam_date\n'
            'up_student,CS111,78,100,2024-11-15\n'
        )
        f = SimpleUploadedFile('test.csv', csv_content.encode(), content_type='text/csv')
        self.client.post(reverse('upload_results'), {'result_file': f})
        # Second pass: confirm
        f2 = SimpleUploadedFile('test.csv', csv_content.encode(), content_type='text/csv')
        self.client.post(reverse('upload_results'), {'result_file': f2, 'confirm': '1'})
        self.assertTrue(Result.objects.filter(student=self.student, subject=self.subject).exists())


# ─────────────────────────────────────────────────────────────────────────────
# 6. Chart API Tests
# ─────────────────────────────────────────────────────────────────────────────
class ChartAPITest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('chart_admin',   'admin')
        self.faculty = make_user('chart_faculty', 'faculty')
        self.student = make_user('chart_student', 'student')
        self.batch   = make_batch('Chart Batch')
        self.subject = make_subject(self.batch, self.faculty, code='CS222')
        make_result(self.student, self.subject, marks=75)
        self.client.force_login(self.admin)

    def _get_json(self, url_name, **params):
        from urllib.parse import urlencode
        url = reverse(url_name)
        if params:
            url += '?' + urlencode(params)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        return r.json()

    def test_pass_fail_api(self):
        data = self._get_json('api_pass_fail')
        self.assertIn('data', data)
        self.assertEqual(data['data'][0], ['Status', 'Count'])

    def test_semester_trend_api(self):
        data = self._get_json('api_semester_trend')
        self.assertIn('data', data)
        self.assertEqual(data['data'][0], ['Semester', 'Average Marks'])

    def test_subject_comparison_api(self):
        data = self._get_json('api_subject_comparison')
        self.assertIn('data', data)

    def test_grade_distribution_api(self):
        data = self._get_json('api_grade_distribution')
        self.assertIn('data', data)
        grades = [row[0] for row in data['data'][1:]]
        self.assertIn('A', grades)

    def test_student_scatter_api(self):
        data = self._get_json('api_student_scatter')
        self.assertIn('data', data)

    def test_summary_stats_api(self):
        data = self._get_json('api_summary_stats')
        self.assertIn('total', data)
        self.assertIn('pass_rate', data)
        self.assertEqual(data['total'], 1)

    def test_batches_api(self):
        data = self._get_json('api_batches')
        self.assertIn('batches', data)
        names = [b['name'] for b in data['batches']]
        self.assertIn('Chart Batch', names)

    def test_subjects_by_semester_api(self):
        data = self._get_json('api_subjects', semester=1)
        self.assertIn('subjects', data)

    def test_api_requires_login(self):
        self.client.logout()
        r = self.client.get(reverse('api_pass_fail'))
        self.assertEqual(r.status_code, 302)   # redirects to login


# ─────────────────────────────────────────────────────────────────────────────
# 7. Student Data Isolation Tests
# ─────────────────────────────────────────────────────────────────────────────
class StudentIsolationTest(TestCase):
    """Critical: students must never see each other's data."""

    def setUp(self):
        self.client   = Client()
        self.faculty  = make_user('iso_faculty', 'faculty')
        self.student1 = make_user('iso_stu1',    'student')
        self.student2 = make_user('iso_stu2',    'student')
        self.batch    = make_batch('Iso Batch')
        self.subject  = make_subject(self.batch, self.faculty, code='CS333')
        make_result(self.student1, self.subject, marks=90)
        make_result(self.student2, self.subject, marks=30)

    def test_student_dashboard_shows_own_results_only(self):
        self.client.force_login(self.student1)
        r = self.client.get(reverse('student_dashboard'))
        self.assertEqual(r.status_code, 200)
        # student1 sees their result
        self.assertContains(r, '90')
        # student1 does NOT see student2's result
        # (30 might appear in other contexts, check student username instead)
        content = r.content.decode()
        self.assertNotIn('iso_stu2', content)

    def test_chart_api_scopes_to_student(self):
        self.client.force_login(self.student1)
        r = self.client.get(reverse('api_pass_fail'))
        data = r.json()
        # student1 has 1 result (90% = pass), so pass=1, fail=0
        self.assertEqual(data['total'], 1)
        pass_count = data['data'][1][1]   # [['Status','Count'],['Pass',N],['Fail',N]]
        self.assertEqual(pass_count, 1)


# ─────────────────────────────────────────────────────────────────────────────
# 8. Export Tests
# ─────────────────────────────────────────────────────────────────────────────
class ExportTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('exp_admin',   'admin')
        self.faculty = make_user('exp_faculty', 'faculty')
        self.student = make_user('exp_student', 'student')
        self.batch   = make_batch('Export Batch')
        self.subject = make_subject(self.batch, self.faculty, code='CS444')
        make_result(self.student, self.subject, marks=77)
        self.client.force_login(self.admin)

    def test_csv_export(self):
        r = self.client.get(reverse('export_csv'))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'text/csv')
        self.assertIn('attachment', r['Content-Disposition'])
        content = b''.join(r.streaming_content).decode()
        self.assertIn('exp_student', content)
        self.assertIn('CS444', content)

    def test_sample_csv_download(self):
        r = self.client.get(reverse('download_sample_csv'))
        self.assertEqual(r.status_code, 200)
        self.assertIn('text/csv', r['Content-Type'])
        self.assertIn('sample', r['Content-Disposition'])


# ─────────────────────────────────────────────────────────────────────────────
# 9. Edit / Update Tests (Phase 4)
# ─────────────────────────────────────────────────────────────────────────────
class EditViewsTest(TestCase):
    """Tests for edit_batch, edit_subject, edit_result views."""

    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('ev_admin',   'admin')
        self.faculty = make_user('ev_faculty', 'faculty')
        self.student = make_user('ev_student', 'student')
        self.batch   = make_batch('Edit Batch')
        self.subject = make_subject(self.batch, self.faculty, code='EV101')
        self.result  = make_result(self.student, self.subject, marks=60)
        self.client.force_login(self.admin)

    # ── Batch edit ──────────────────────────────────────────────────────────
    def test_edit_batch_get(self):
        r = self.client.get(reverse('edit_batch', args=[self.batch.id]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Edit Batch')

    def test_edit_batch_post_updates_name(self):
        r = self.client.post(reverse('edit_batch', args=[self.batch.id]), {
            'name': 'Renamed Batch', 'department': 'ECE',
            'start_year': 2022, 'end_year': 2026,
        })
        self.assertEqual(r.status_code, 302)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.name, 'Renamed Batch')
        self.assertEqual(self.batch.department, 'ECE')

    def test_edit_batch_requires_admin(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('edit_batch', args=[self.batch.id]))
        self.assertEqual(r.status_code, 403)

    # ── Subject edit ────────────────────────────────────────────────────────
    def test_edit_subject_get(self):
        r = self.client.get(reverse('edit_subject', args=[self.subject.id]))
        self.assertEqual(r.status_code, 200)

    def test_edit_subject_post_updates_code(self):
        r = self.client.post(reverse('edit_subject', args=[self.subject.id]), {
            'name': 'Updated Subject', 'code': 'EV999',
            'semester': 2, 'batch': self.batch.id, 'faculty': self.faculty.id,
        })
        self.assertEqual(r.status_code, 302)
        self.subject.refresh_from_db()
        self.assertEqual(self.subject.code, 'EV999')
        self.assertEqual(self.subject.semester, 2)

    def test_edit_subject_clear_faculty(self):
        r = self.client.post(reverse('edit_subject', args=[self.subject.id]), {
            'name': self.subject.name, 'code': self.subject.code,
            'semester': self.subject.semester, 'batch': self.batch.id,
            'faculty': '',   # unassign faculty
        })
        self.assertEqual(r.status_code, 302)
        self.subject.refresh_from_db()
        self.assertIsNone(self.subject.faculty)

    # ── Result edit ─────────────────────────────────────────────────────────
    def test_edit_result_get(self):
        r = self.client.get(reverse('edit_result', args=[self.result.id]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, str(self.result.marks_obtained))

    def test_edit_result_updates_marks_and_grade(self):
        r = self.client.post(reverse('edit_result', args=[self.result.id]), {
            'marks_obtained': '92', 'max_marks': '100',
            'exam_date': '2024-11-15',
        })
        self.assertEqual(r.status_code, 302)
        self.result.refresh_from_db()
        self.assertEqual(float(self.result.marks_obtained), 92.0)
        self.assertEqual(self.result.grade, 'O')   # 92% = Outstanding

    def test_edit_result_recomputes_grade_to_fail(self):
        r = self.client.post(reverse('edit_result', args=[self.result.id]), {
            'marks_obtained': '25', 'max_marks': '100',
            'exam_date': '2024-11-15',
        })
        self.result.refresh_from_db()
        self.assertEqual(self.result.grade, 'F')

    def test_edit_result_requires_admin(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('edit_result', args=[self.result.id]))
        self.assertEqual(r.status_code, 403)

    def test_edit_result_marks_exceed_max(self):
        r = self.client.post(reverse('edit_result', args=[self.result.id]), {
            'marks_obtained': '110', 'max_marks': '100',
            'exam_date': '2024-11-15',
        })
        # View shows error message and stays on page (200) OR redirects;
        # either way the record must NOT be saved with invalid marks
        self.result.refresh_from_db()
        self.assertNotEqual(float(self.result.marks_obtained), 110.0)


# ─────────────────────────────────────────────────────────────────────────────
# 10. Bulk Delete Tests
# ─────────────────────────────────────────────────────────────────────────────
class BulkDeleteTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('bd_admin',   'admin')
        self.faculty = make_user('bd_faculty', 'faculty')
        self.batch   = make_batch('Bulk Delete Batch')
        self.subject = make_subject(self.batch, self.faculty, code='BD101')
        self.students = [make_user(f'bd_stu{i}', 'student') for i in range(5)]
        self.results  = [make_result(s, self.subject, marks=50+i*5) for i, s in enumerate(self.students)]
        self.client.force_login(self.admin)

    def test_bulk_delete_selected_results(self):
        ids = [str(r.id) for r in self.results[:3]]
        r = self.client.post(reverse('bulk_delete_results'), {'result_ids': ids})
        self.assertEqual(r.status_code, 302)
        remaining = Result.objects.filter(id__in=[int(i) for i in ids]).count()
        self.assertEqual(remaining, 0)
        # Other 2 results should still exist
        self.assertEqual(Result.objects.count(), 2)

    def test_bulk_delete_empty_selection_shows_warning(self):
        r = self.client.post(reverse('bulk_delete_results'), {'result_ids': []})
        self.assertEqual(r.status_code, 302)
        # All results still present
        self.assertEqual(Result.objects.count(), 5)

    def test_bulk_delete_requires_admin(self):
        self.client.force_login(self.students[0])
        r = self.client.post(reverse('bulk_delete_results'), {
            'result_ids': [str(self.results[0].id)]
        })
        self.assertEqual(r.status_code, 403)


# ─────────────────────────────────────────────────────────────────────────────
# 11. Admin Settings Page
# ─────────────────────────────────────────────────────────────────────────────
class AdminSettingsTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('as_admin',   'admin')
        self.student = make_user('as_student', 'student')

    def test_settings_page_loads_for_admin(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse('admin_settings'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Performance Alert')
        self.assertContains(r, 'EMAIL_BACKEND')

    def test_settings_page_blocked_for_student(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('admin_settings'))
        self.assertEqual(r.status_code, 403)

    def test_settings_shows_threshold(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse('admin_settings'))
        self.assertContains(r, '40')   # default threshold


# ─────────────────────────────────────────────────────────────────────────────
# 12. Faculty Export CSV Test
# ─────────────────────────────────────────────────────────────────────────────
class FacultyExportTest(TestCase):
    def setUp(self):
        self.client   = Client()
        self.faculty1 = make_user('fx_fac1', 'faculty')
        self.faculty2 = make_user('fx_fac2', 'faculty')
        self.student  = make_user('fx_stu',  'student')
        self.batch    = make_batch('Faculty Export Batch')
        self.sub1     = make_subject(self.batch, self.faculty1, code='FX101')
        self.sub2     = make_subject(self.batch, self.faculty2, code='FX102', semester=2)
        make_result(self.student, self.sub1, marks=80)
        make_result(self.student, self.sub2, marks=55)

    def test_faculty_csv_only_own_subjects(self):
        self.client.force_login(self.faculty1)
        r = self.client.get(reverse('faculty_export_csv'))
        self.assertEqual(r.status_code, 200)
        self.assertIn('text/csv', r['Content-Type'])
        content = b''.join(r.streaming_content).decode()
        self.assertIn('FX101', content)        # faculty1's subject → present
        self.assertNotIn('FX102', content)     # faculty2's subject → absent

    def test_faculty_csv_requires_faculty_role(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('faculty_export_csv'))
        self.assertEqual(r.status_code, 403)

    def test_faculty_csv_filter_by_subject(self):
        self.client.force_login(self.faculty1)
        r = self.client.get(reverse('faculty_export_csv') + f'?subject={self.sub1.id}')
        content = b''.join(r.streaming_content).decode()
        self.assertIn('FX101', content)


# ─────────────────────────────────────────────────────────────────────────────
# 13. Profile Page Tests
# ─────────────────────────────────────────────────────────────────────────────
class ProfilePageTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.student = make_user('prof_stu', 'student')
        self.admin   = make_user('prof_adm', 'admin')

    def test_profile_page_loads(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('my_profile'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'prof_stu')

    def test_profile_requires_login(self):
        r = self.client.get(reverse('my_profile'))
        self.assertEqual(r.status_code, 302)

    def test_profile_update_name(self):
        self.client.force_login(self.student)
        r = self.client.post(reverse('my_profile'), {
            'first_name': 'John', 'last_name': 'Doe',
            'email': 'john@test.com', 'phone': '1234567890',
            'department': 'CSE',
        })
        self.assertEqual(r.status_code, 302)
        self.student.refresh_from_db()
        self.assertEqual(self.student.first_name, 'John')
        self.assertEqual(self.student.last_name,  'Doe')

    def test_profile_password_change_correct(self):
        self.client.force_login(self.student)
        r = self.client.post(reverse('my_profile'), {
            'first_name': 'John', 'last_name': 'Doe',
            'email': 'john@test.com', 'phone': '', 'department': '',
            'old_password': 'pass1234',
            'new_password': 'newpass99',
            'new_password2': 'newpass99',
        })
        self.assertEqual(r.status_code, 302)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password('newpass99'))

    def test_profile_password_change_wrong_old(self):
        self.client.force_login(self.student)
        r = self.client.post(reverse('my_profile'), {
            'first_name': 'John', 'last_name': 'Doe',
            'email': '', 'phone': '', 'department': '',
            'old_password': 'wrongpassword',
            'new_password': 'newpass99',
            'new_password2': 'newpass99',
        })
        # Password should NOT have changed
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password('pass1234'))

    def test_profile_password_mismatch(self):
        self.client.force_login(self.student)
        r = self.client.post(reverse('my_profile'), {
            'first_name': 'John', 'last_name': 'Doe',
            'email': '', 'phone': '', 'department': '',
            'old_password': 'pass1234',
            'new_password': 'newpass99',
            'new_password2': 'differentpass',
        })
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password('pass1234'))  # unchanged

    def test_all_roles_can_access_profile(self):
        for role in ['admin', 'faculty', 'hod', 'student']:
            u = make_user(f'prof_{role}2', role)
            self.client.force_login(u)
            r = self.client.get(reverse('my_profile'))
            self.assertEqual(r.status_code, 200, f'Failed for role: {role}')


# ─────────────────────────────────────────────────────────────────────────────
# 14. Result Slip Tests
# ─────────────────────────────────────────────────────────────────────────────
class ResultSlipTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.faculty = make_user('rs_faculty', 'faculty')
        self.student = make_user('rs_student', 'student')
        self.admin   = make_user('rs_admin',   'admin')
        self.batch   = make_batch('Slip Batch')
        self.sub1    = make_subject(self.batch, self.faculty, code='RS101', semester=1)
        self.sub2    = make_subject(self.batch, self.faculty, code='RS102', semester=2)
        make_result(self.student, self.sub1, marks=85)
        make_result(self.student, self.sub2, marks=72)

    def test_result_slip_loads_for_student(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('result_slip'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'rs_student')
        self.assertContains(r, 'RS101')
        self.assertContains(r, 'RS102')

    def test_result_slip_blocked_for_admin(self):
        self.client.force_login(self.admin)
        r = self.client.get(reverse('result_slip'))
        self.assertEqual(r.status_code, 403)

    def test_result_slip_blocked_for_faculty(self):
        self.client.force_login(self.faculty)
        r = self.client.get(reverse('result_slip'))
        self.assertEqual(r.status_code, 403)

    def test_result_slip_semester_filter(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('result_slip') + '?semester=1')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'RS101')
        self.assertNotContains(r, 'RS102')

    def test_result_slip_shows_correct_totals(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('result_slip'))
        self.assertContains(r, '2')   # 2 subjects total


# ─────────────────────────────────────────────────────────────────────────────
# 15. Template Tag Tests
# ─────────────────────────────────────────────────────────────────────────────
class TemplateTagTest(TestCase):
    def test_get_item_returns_value(self):
        from core.templatetags.edupulse_tags import get_item
        d = {1: 'one', 'key': 'val'}
        self.assertEqual(get_item(d, 1), 'one')
        self.assertEqual(get_item(d, 'key'), 'val')
        self.assertIsNone(get_item(d, 'missing'))

    def test_get_item_none_dict(self):
        from core.templatetags.edupulse_tags import get_item
        self.assertIsNone(get_item(None, 'anything'))

    def test_grade_badge_color(self):
        from core.templatetags.edupulse_tags import grade_badge_color
        self.assertEqual(grade_badge_color('O'),  'success')
        self.assertEqual(grade_badge_color('A+'), 'success')
        self.assertEqual(grade_badge_color('A'),  'primary')
        self.assertEqual(grade_badge_color('B+'), 'info')
        self.assertEqual(grade_badge_color('B'),  'info')
        self.assertEqual(grade_badge_color('C'),  'warning')
        self.assertEqual(grade_badge_color('F'),  'danger')
        self.assertEqual(grade_badge_color('?'),  'secondary')


# ─────────────────────────────────────────────────────────────────────────────
# 16. Excel Export Test
# ─────────────────────────────────────────────────────────────────────────────
class XlsxExportTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('xl_admin',   'admin')
        self.faculty = make_user('xl_faculty', 'faculty')
        self.student = make_user('xl_student', 'student')
        self.batch   = make_batch('Excel Batch')
        self.subject = make_subject(self.batch, self.faculty, code='XL101')
        make_result(self.student, self.subject, marks=88)
        self.client.force_login(self.admin)

    def test_xlsx_export_returns_correct_content_type(self):
        r = self.client.get(reverse('export_xlsx'))
        self.assertEqual(r.status_code, 200)
        self.assertIn('spreadsheetml', r['Content-Type'])

    def test_xlsx_export_has_attachment_header(self):
        r = self.client.get(reverse('export_xlsx'))
        self.assertIn('attachment', r['Content-Disposition'])
        self.assertIn('.xlsx', r['Content-Disposition'])

    def test_xlsx_export_is_valid_excel(self):
        import io, openpyxl
        r = self.client.get(reverse('export_xlsx'))
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        self.assertIn('EduPulse Results', wb.sheetnames)
        self.assertIn('Summary', wb.sheetnames)

    def test_xlsx_export_contains_result_data(self):
        import io, openpyxl
        r = self.client.get(reverse('export_xlsx'))
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        ws = wb['EduPulse Results']
        # Row 1 = headers, row 2 = first data row
        usernames = [ws.cell(row=i, column=2).value for i in range(2, ws.max_row + 1)]
        self.assertIn('xl_student', usernames)

    def test_xlsx_export_requires_admin(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('export_xlsx'))
        self.assertEqual(r.status_code, 403)


# ─────────────────────────────────────────────────────────────────────────────
# 17. Percentile Calculation Test
# ─────────────────────────────────────────────────────────────────────────────
class PercentileTest(TestCase):
    def setUp(self):
        self.client   = Client()
        self.faculty  = make_user('pc_faculty', 'faculty')
        self.batch    = make_batch('Percentile Batch')
        self.subject  = make_subject(self.batch, self.faculty, code='PC101')
        # 5 students with marks 50,60,70,80,90
        self.students = [make_user(f'pc_stu{i}', 'student') for i in range(5)]
        marks_list = [50, 60, 70, 80, 90]
        self.results  = [
            make_result(s, self.subject, marks=m)
            for s, m in zip(self.students, marks_list)
        ]

    def test_percentile_in_student_context(self):
        """Top student (90 marks) should have highest percentile."""
        self.client.force_login(self.students[4])  # 90 marks
        r = self.client.get(reverse('student_dashboard'))
        self.assertEqual(r.status_code, 200)
        pmap = r.context['percentile_map']
        top_result = self.results[4]
        self.assertEqual(pmap[top_result.id], 100.0)  # scored highest → 100th percentile

    def test_percentile_bottom_student(self):
        """Lowest student (50 marks) should be 20th percentile (1/5 * 100)."""
        self.client.force_login(self.students[0])  # 50 marks
        r = self.client.get(reverse('student_dashboard'))
        pmap = r.context['percentile_map']
        bottom_result = self.results[0]
        self.assertEqual(pmap[bottom_result.id], 20.0)

    def test_best_and_worst_subject_in_context(self):
        """Best and worst subject keys present when student has >1 result."""
        fac2 = make_user('pc_fac2', 'faculty')
        sub2 = make_subject(self.batch, fac2, code='PC102', semester=2)
        make_result(self.students[0], sub2, marks=30)  # worse subject
        self.client.force_login(self.students[0])
        r = self.client.get(reverse('student_dashboard'))
        self.assertIsNotNone(r.context['best_subject'])
        self.assertIsNotNone(r.context['worst_subject'])


# ─────────────────────────────────────────────────────────────────────────────
# 18. Leaderboard Tests
# ─────────────────────────────────────────────────────────────────────────────
class LeaderboardTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('lb_admin',   'admin')
        self.faculty = make_user('lb_faculty', 'faculty')
        self.batch   = make_batch('LB Batch')
        self.subject = make_subject(self.batch, self.faculty, code='LB101')
        self.students = [make_user(f'lb_stu{i}', 'student') for i in range(5)]
        for i, s in enumerate(self.students):
            make_result(s, self.subject, marks=50 + i * 10)
        self.client.force_login(self.admin)

    def test_leaderboard_loads(self):
        r = self.client.get(reverse('leaderboard'))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Leaderboard')

    def test_leaderboard_blocked_for_students(self):
        self.client.force_login(self.students[0])
        r = self.client.get(reverse('leaderboard'))
        self.assertEqual(r.status_code, 403)

    def test_leaderboard_shows_top_student_first(self):
        r = self.client.get(reverse('leaderboard'))
        lb = list(r.context['leaderboard'])
        # lb_stu4 has highest marks (90), should be first
        self.assertEqual(lb[0]['student__username'], 'lb_stu4')

    def test_leaderboard_filter_by_batch(self):
        r = self.client.get(reverse('leaderboard') + f'?batch={self.batch.id}')
        self.assertEqual(r.status_code, 200)
        lb = list(r.context['leaderboard'])
        self.assertEqual(len(lb), 5)

    def test_leaderboard_empty_batch_filter(self):
        other_batch = make_batch('Other LB Batch')
        r = self.client.get(reverse('leaderboard') + f'?batch={other_batch.id}')
        lb = list(r.context['leaderboard'])
        self.assertEqual(len(lb), 0)


# ─────────────────────────────────────────────────────────────────────────────
# 19. Faculty Subject Detail Tests
# ─────────────────────────────────────────────────────────────────────────────
class FacultySubjectDetailTest(TestCase):
    def setUp(self):
        self.client   = Client()
        self.faculty1 = make_user('fsd_fac1', 'faculty')
        self.faculty2 = make_user('fsd_fac2', 'faculty')
        self.student  = make_user('fsd_stu',  'student')
        self.batch    = make_batch('FSD Batch')
        self.sub1 = make_subject(self.batch, self.faculty1, code='FSD101')
        self.sub2 = make_subject(self.batch, self.faculty2, code='FSD102', semester=2)
        make_result(self.student, self.sub1, marks=85)
        make_result(self.student, self.sub2, marks=70)

    def test_faculty_can_view_own_subject(self):
        self.client.force_login(self.faculty1)
        r = self.client.get(reverse('faculty_subject_detail', args=[self.sub1.id]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'FSD101')

    def test_faculty_cannot_view_other_subject(self):
        self.client.force_login(self.faculty1)
        r = self.client.get(reverse('faculty_subject_detail', args=[self.sub2.id]))
        self.assertEqual(r.status_code, 404)  # get_object_or_404 with faculty filter

    def test_subject_detail_shows_student_result(self):
        self.client.force_login(self.faculty1)
        r = self.client.get(reverse('faculty_subject_detail', args=[self.sub1.id]))
        self.assertContains(r, 'fsd_stu')
        self.assertContains(r, '85')

    def test_student_cannot_access_faculty_subject_detail(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('faculty_subject_detail', args=[self.sub1.id]))
        self.assertEqual(r.status_code, 403)

    def test_subject_stats_in_context(self):
        self.client.force_login(self.faculty1)
        r = self.client.get(reverse('faculty_subject_detail', args=[self.sub1.id]))
        self.assertEqual(r.context['total'], 1)
        self.assertEqual(float(r.context['highest']), 85.0)
        self.assertEqual(float(r.context['lowest']),  85.0)


# ─────────────────────────────────────────────────────────────────────────────
# 20. HOD Subject Detail Tests
# ─────────────────────────────────────────────────────────────────────────────
class HODSubjectDetailTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.hod     = make_user('hsd_hod',     'hod')
        self.faculty = make_user('hsd_faculty', 'faculty')
        self.student = make_user('hsd_student', 'student')
        self.batch   = make_batch('HSD Batch')
        self.subject = make_subject(self.batch, self.faculty, code='HSD101')
        make_result(self.student, self.subject, marks=78)

    def test_hod_can_view_any_subject(self):
        self.client.force_login(self.hod)
        r = self.client.get(reverse('hod_subject_detail', args=[self.subject.id]))
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'HSD101')

    def test_student_cannot_view_hod_subject_detail(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('hod_subject_detail', args=[self.subject.id]))
        self.assertEqual(r.status_code, 403)

    def test_subject_detail_context_correct(self):
        self.client.force_login(self.hod)
        r = self.client.get(reverse('hod_subject_detail', args=[self.subject.id]))
        self.assertEqual(r.context['total'], 1)
        self.assertEqual(float(r.context['avg']), 78.0)
        self.assertEqual(r.context['pass_count'], 1)
        self.assertEqual(r.context['fail_count'], 0)

    def test_subject_detail_shows_student(self):
        self.client.force_login(self.hod)
        r = self.client.get(reverse('hod_subject_detail', args=[self.subject.id]))
        self.assertContains(r, 'hsd_student')


# ─────────────────────────────────────────────────────────────────────────────
# 21. GPA / CGPA Calculation Tests
# ─────────────────────────────────────────────────────────────────────────────
class GPATest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.faculty = make_user('gpa_faculty', 'faculty')
        self.student = make_user('gpa_student', 'student')
        self.batch   = make_batch('GPA Batch')

    def _make_sem_subject(self, code, semester):
        return make_subject(self.batch, self.faculty, code=code, semester=semester)

    def test_cgpa_present_in_context(self):
        sub = self._make_sem_subject('GPA101', 1)
        make_result(self.student, sub, marks=80)
        self.client.force_login(self.student)
        r = self.client.get(reverse('student_dashboard'))
        self.assertIn('cgpa', r.context)
        self.assertIn('semester_gpas', r.context)

    def test_cgpa_zero_when_no_results(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('student_dashboard'))
        self.assertEqual(r.context['cgpa'], 0.0)

    def test_cgpa_calculation_90_percent(self):
        """90% average → GPA 9.0 → CGPA 9.0 for one semester."""
        sub = self._make_sem_subject('GPA201', 1)
        make_result(self.student, sub, marks=90)
        self.client.force_login(self.student)
        r = self.client.get(reverse('student_dashboard'))
        # 90% → 10 GPA / 10 = 1.0... wait, formula: avg_pct / 10
        # 90/100 = 90% → 90/10 = 9.0 GPA
        self.assertAlmostEqual(r.context['cgpa'], 9.0)

    def test_semester_gpas_keyed_by_semester_number(self):
        sub1 = self._make_sem_subject('GPA301', 1)
        sub2 = self._make_sem_subject('GPA302', 2)
        make_result(self.student, sub1, marks=80)
        make_result(self.student, sub2, marks=60)
        self.client.force_login(self.student)
        r = self.client.get(reverse('student_dashboard'))
        gpas = r.context['semester_gpas']
        self.assertIn(1, gpas)
        self.assertIn(2, gpas)
        self.assertAlmostEqual(gpas[1], 8.0)  # 80% → 8.0 GPA
        self.assertAlmostEqual(gpas[2], 6.0)  # 60% → 6.0 GPA


# ─────────────────────────────────────────────────────────────────────────────
# 22. Sample Excel Template Download Test
# ─────────────────────────────────────────────────────────────────────────────
class SampleXlsxTest(TestCase):
    def setUp(self):
        self.client  = Client()
        self.admin   = make_user('sx_admin',   'admin')
        self.student = make_user('sx_student', 'student')
        self.client.force_login(self.admin)

    def test_xlsx_template_download(self):
        r = self.client.get(reverse('download_sample_xlsx'))
        self.assertEqual(r.status_code, 200)
        self.assertIn('spreadsheetml', r['Content-Type'])
        self.assertIn('attachment', r['Content-Disposition'])
        self.assertIn('sample', r['Content-Disposition'])

    def test_xlsx_template_is_valid_workbook(self):
        import io, openpyxl
        r = self.client.get(reverse('download_sample_xlsx'))
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        self.assertIn('Results Upload Template', wb.sheetnames)
        self.assertIn('Instructions', wb.sheetnames)

    def test_xlsx_template_has_correct_headers(self):
        import io, openpyxl
        r = self.client.get(reverse('download_sample_xlsx'))
        wb = openpyxl.load_workbook(io.BytesIO(r.content))
        ws = wb['Results Upload Template']
        headers = [ws.cell(row=1, column=i).value for i in range(1, 6)]
        self.assertEqual(headers, ['username','subject_code','marks_obtained','max_marks','exam_date'])

    def test_xlsx_template_blocked_for_students(self):
        self.client.force_login(self.student)
        r = self.client.get(reverse('download_sample_xlsx'))
        self.assertEqual(r.status_code, 403)

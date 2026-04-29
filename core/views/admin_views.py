"""
core/views/admin_views.py  –  Admin-Only Views
Covers: Dashboard, User Management, CSV/Excel Upload & Validation,
        Batch & Subject management, Report generation.
"""

import csv
import io
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.models import User
from django.contrib import messages
from django.http import HttpResponse, StreamingHttpResponse
from django.db import transaction
from django.db.models import Count, Avg, Q
from django.core.mail import send_mail
from django.conf import settings

from core.decorators import admin_required, staff_required
from core.models import Profile, Batch, Subject, Result, AuditLog

try:
    import openpyxl
    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
    from reportlab.lib.styles import getSampleStyleSheet
    REPORTLAB_AVAILABLE = True
except ImportError:
    REPORTLAB_AVAILABLE = False


# ─────────────────────────────────────────────────────────────────────────────
# ADMIN DASHBOARD
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def admin_dashboard(request):
    """Overview stats for the admin."""
    context = {
        'total_students': User.objects.filter(profile__role='student').count(),
        'total_faculty':  User.objects.filter(profile__role='faculty').count(),
        'total_subjects': Subject.objects.count(),
        'total_results':  Result.objects.count(),
        'total_batches':  Batch.objects.count(),
        'recent_uploads': Result.objects.select_related('subject', 'student')
                                        .order_by('-uploaded_at')[:10],
    }
    return render(request, 'admin_panel/dashboard.html', context)


# ─────────────────────────────────────────────────────────────────────────────
# USER MANAGEMENT
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def user_list(request):
    """List all users with their roles."""
    role_filter = request.GET.get('role', '')
    users = User.objects.select_related('profile').order_by('username')
    if role_filter:
        users = users.filter(profile__role=role_filter)
    return render(request, 'admin_panel/user_list.html', {
        'users': users,
        'role_filter': role_filter,
        'roles': Profile.ROLE_CHOICES,
    })


@admin_required
def create_user(request):
    """Create a new user with a role."""
    batches = Batch.objects.all()
    if request.method == 'POST':
        username   = request.POST.get('username', '').strip()
        email      = request.POST.get('email', '').strip()
        password   = request.POST.get('password', '')
        first_name = request.POST.get('first_name', '').strip()
        last_name  = request.POST.get('last_name', '').strip()
        role       = request.POST.get('role', '')
        department = request.POST.get('department', '').strip()
        phone      = request.POST.get('phone', '').strip()

        if User.objects.filter(username=username).exists():
            messages.error(request, f"Username '{username}' already exists.")
            return render(request, 'admin_panel/create_user.html',
                          {'roles': Profile.ROLE_CHOICES, 'batches': batches})

        with transaction.atomic():
            user = User.objects.create_user(
                username=username, email=email, password=password,
                first_name=first_name, last_name=last_name
            )
            Profile.objects.create(user=user, role=role,
                                   department=department, phone=phone)

        messages.success(request, f"User '{username}' created successfully as {role}.")
        return redirect('user_list')

    return render(request, 'admin_panel/create_user.html',
                  {'roles': Profile.ROLE_CHOICES, 'batches': batches})


@admin_required
def delete_user(request, user_id):
    """Delete a user (and their profile via CASCADE)."""
    user = get_object_or_404(User, id=user_id)
    if request.method == 'POST':
        name = user.username
        user.delete()
        messages.success(request, f"User '{name}' deleted.")
    return redirect('user_list')


# ─────────────────────────────────────────────────────────────────────────────
# BATCH MANAGEMENT
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def batch_list(request):
    batches = Batch.objects.annotate(
        subject_count=Count('subjects'),
    ).order_by('-start_year')
    return render(request, 'admin_panel/batch_list.html', {'batches': batches})


@admin_required
def create_batch(request):
    if request.method == 'POST':
        name       = request.POST.get('name', '').strip()
        department = request.POST.get('department', '').strip()
        start_year = request.POST.get('start_year', '')
        end_year   = request.POST.get('end_year', '')
        try:
            Batch.objects.create(name=name, department=department,
                                 start_year=int(start_year), end_year=int(end_year))
            messages.success(request, f"Batch '{name}' created.")
        except Exception as e:
            messages.error(request, f"Error: {e}")
        return redirect('batch_list')
    return render(request, 'admin_panel/create_batch.html')


# ─────────────────────────────────────────────────────────────────────────────
# SUBJECT MANAGEMENT
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def subject_list(request):
    batch_id = request.GET.get('batch', '')
    subjects = Subject.objects.select_related('batch', 'faculty').order_by('semester', 'code')
    if batch_id:
        subjects = subjects.filter(batch_id=batch_id)
    return render(request, 'admin_panel/subject_list.html', {
        'subjects': subjects,
        'batches': Batch.objects.all(),
        'batch_id': batch_id,
    })


@admin_required
def create_subject(request):
    batches  = Batch.objects.all()
    faculties = User.objects.filter(profile__role='faculty')
    if request.method == 'POST':
        name      = request.POST.get('name', '').strip()
        code      = request.POST.get('code', '').strip()
        semester  = request.POST.get('semester', '')
        batch_id  = request.POST.get('batch', '')
        faculty_id = request.POST.get('faculty', '') or None
        try:
            Subject.objects.create(
                name=name, code=code, semester=int(semester),
                batch_id=int(batch_id),
                faculty_id=int(faculty_id) if faculty_id else None
            )
            messages.success(request, f"Subject '{code}' created.")
        except Exception as e:
            messages.error(request, f"Error: {e}")
        return redirect('subject_list')
    return render(request, 'admin_panel/create_subject.html', {
        'batches': batches, 'faculties': faculties,
        'semesters': range(1, 9),
    })


# ─────────────────────────────────────────────────────────────────────────────
# CSV / EXCEL UPLOAD & VALIDATION
# ─────────────────────────────────────────────────────────────────────────────
def _parse_rows(rows, headers):
    """
    Internal: iterates over rows from CSV or Excel.
    Returns list of dicts keyed by lowered header names.
    """
    required_cols = {'username', 'subject_code', 'marks_obtained', 'max_marks', 'exam_date'}
    lowered = [h.strip().lower().replace(' ', '_') for h in headers]
    missing = required_cols - set(lowered)
    if missing:
        return None, f"Missing required columns: {', '.join(missing)}"

    records = []
    for row in rows:
        record = {lowered[i]: str(v).strip() for i, v in enumerate(row)}
        records.append(record)
    return records, None


def _validate_and_prepare(records):
    """
    Validates each row. Returns (valid_results, errors_list).
    valid_results: list of unsaved Result objects
    errors_list:   list of strings describing problems
    """
    errors  = []
    results = []
    seen    = set()  # For duplicate detection within the file itself

    for idx, rec in enumerate(records, start=2):  # Row 2 = first data row (row 1 = header)
        row_errors = []

        # ── Username → Student User ──────────────────────────────────────────
        username = rec.get('username', '')
        try:
            student = User.objects.get(username=username, profile__role='student')
        except User.DoesNotExist:
            row_errors.append(f"Student '{username}' not found.")
            student = None

        # ── Subject Code → Subject ───────────────────────────────────────────
        subject_code = rec.get('subject_code', '')
        try:
            subject = Subject.objects.get(code=subject_code)
        except Subject.DoesNotExist:
            row_errors.append(f"Subject code '{subject_code}' not found.")
            subject = None

        # ── Marks ────────────────────────────────────────────────────────────
        try:
            marks = Decimal(rec.get('marks_obtained', ''))
            if marks < 0:
                row_errors.append("marks_obtained cannot be negative.")
        except InvalidOperation:
            row_errors.append(f"marks_obtained '{rec.get('marks_obtained')}' is not a number.")
            marks = None

        try:
            max_m = Decimal(rec.get('max_marks', '100'))
            if max_m <= 0:
                row_errors.append("max_marks must be > 0.")
        except InvalidOperation:
            row_errors.append(f"max_marks '{rec.get('max_marks')}' is not a number.")
            max_m = Decimal('100')

        if marks is not None and max_m and marks > max_m:
            row_errors.append(f"marks_obtained ({marks}) > max_marks ({max_m}).")

        # ── Exam Date ────────────────────────────────────────────────────────
        exam_date_str = rec.get('exam_date', '')
        exam_date = None
        for fmt in ('%Y-%m-%d', '%d/%m/%Y', '%d-%m-%Y', '%m/%d/%Y'):
            try:
                exam_date = datetime.strptime(exam_date_str, fmt).date()
                break
            except ValueError:
                continue
        if exam_date is None:
            row_errors.append(f"exam_date '{exam_date_str}' is not a valid date (use YYYY-MM-DD).")

        # ── Duplicate check (within file) ────────────────────────────────────
        if student and subject and exam_date:
            key = (student.id, subject.id, exam_date)
            if key in seen:
                row_errors.append("Duplicate entry in this file.")
            else:
                seen.add(key)

            # Also check DB
            if Result.objects.filter(student=student, subject=subject,
                                     exam_date=exam_date).exists():
                row_errors.append("Result already exists in database for this student/subject/date.")

        if row_errors:
            errors.append(f"Row {idx}: " + " | ".join(row_errors))
        elif student and subject and marks is not None and exam_date:
            results.append(Result(
                student=student,
                subject=subject,
                marks_obtained=marks,
                max_marks=max_m,
                exam_date=exam_date,
            ))

    return results, errors


@admin_required
def upload_results(request):
    """
    GET:  Show upload form.
    POST: Parse CSV/Excel → Validate → Show preview report → Confirm to save.
    """
    if request.method == 'GET':
        return render(request, 'admin_panel/upload_results.html')

    uploaded_file = request.FILES.get('result_file')
    if not uploaded_file:
        messages.error(request, "Please select a file to upload.")
        return render(request, 'admin_panel/upload_results.html')

    filename  = uploaded_file.name.lower()
    headers   = []
    rows      = []

    # ── Parse CSV ────────────────────────────────────────────────────────────
    if filename.endswith('.csv'):
        try:
            content = uploaded_file.read().decode('utf-8-sig')  # handles BOM
            reader  = csv.reader(io.StringIO(content))
            all_rows = list(reader)
            if not all_rows:
                messages.error(request, "CSV file is empty.")
                return render(request, 'admin_panel/upload_results.html')
            headers = all_rows[0]
            rows    = all_rows[1:]
        except Exception as e:
            messages.error(request, f"Could not parse CSV: {e}")
            return render(request, 'admin_panel/upload_results.html')

    # ── Parse Excel (.xlsx) ──────────────────────────────────────────────────
    elif filename.endswith('.xlsx') and OPENPYXL_AVAILABLE:
        try:
            wb    = openpyxl.load_workbook(uploaded_file, read_only=True, data_only=True)
            ws    = wb.active
            all_r = list(ws.iter_rows(values_only=True))
            if not all_r:
                messages.error(request, "Excel file is empty.")
                return render(request, 'admin_panel/upload_results.html')
            headers = [str(c) if c is not None else '' for c in all_r[0]]
            rows    = [[str(c) if c is not None else '' for c in row] for row in all_r[1:]]
        except Exception as e:
            messages.error(request, f"Could not parse Excel: {e}")
            return render(request, 'admin_panel/upload_results.html')
    else:
        messages.error(request, "Unsupported file format. Please upload .csv or .xlsx")
        return render(request, 'admin_panel/upload_results.html')

    # ── Validate ─────────────────────────────────────────────────────────────
    records, parse_error = _parse_rows(rows, headers)
    if parse_error:
        messages.error(request, parse_error)
        return render(request, 'admin_panel/upload_results.html')

    valid_results, errors = _validate_and_prepare(records)

    # ── Confirm & Save ───────────────────────────────────────────────────────
    if request.POST.get('confirm') == '1' and valid_results:
        with transaction.atomic():
            for r in valid_results:
                r.uploaded_by = request.user
                r.save()
        # Send upload confirmation email to admin
        send_mail(
            subject="[EduPulse] Upload Confirmation",
            message=(
                f"Upload completed by {request.user.username}.\n"
                f"Records saved: {len(valid_results)}\n"
                f"Rows with errors: {len(errors)}"
            ),
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[request.user.email] if request.user.email else [],
            fail_silently=True,
        )
        messages.success(request, f"{len(valid_results)} result(s) saved successfully!")
        return redirect('admin_dashboard')

    return render(request, 'admin_panel/upload_preview.html', {
        'valid_count': len(valid_results),
        'errors':      errors,
        'error_count': len(errors),
        'preview':     valid_results[:20],  # Show first 20 valid rows as preview
    })


# ─────────────────────────────────────────────────────────────────────────────
# CSV EXPORT (Admin – all results)
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def export_results_csv(request):
    """Streams all results as a CSV download."""

    def generate():
        yield ','.join(['Student', 'Subject Code', 'Subject Name', 'Semester',
                        'Batch', 'Marks', 'Max Marks', 'Grade', 'Exam Date']) + '\n'
        for r in Result.objects.select_related('student', 'subject',
                                               'subject__batch').iterator():
            yield ','.join([
                r.student.username,
                r.subject.code,
                f'"{r.subject.name}"',
                str(r.subject.semester),
                f'"{r.subject.batch.name}"',
                str(r.marks_obtained),
                str(r.max_marks),
                r.grade,
                str(r.exam_date),
            ]) + '\n'

    response = StreamingHttpResponse(generate(), content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="edupulse_results.csv"'
    return response


# ─────────────────────────────────────────────────────────────────────────────
# PDF REPORT (Admin)
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def export_results_pdf(request):
    """Generates a PDF performance report using ReportLab."""
    if not REPORTLAB_AVAILABLE:
        messages.error(request, "ReportLab is not installed. Run: pip install reportlab")
        return redirect('admin_dashboard')

    buffer   = io.BytesIO()
    doc      = SimpleDocTemplate(buffer, pagesize=A4, title="EduPulse Performance Report")
    styles   = getSampleStyleSheet()
    elements = []

    # Title
    elements.append(Paragraph("EduPulse – Academic Performance Report", styles['Title']))
    elements.append(Spacer(1, 12))

    # Summary stats
    from django.db.models import Avg, Count
    stats = Result.objects.aggregate(
        total=Count('id'),
        avg_marks=Avg('marks_obtained'),
        pass_count=Count('id', filter=Q(grade__in=['O','A+','A','B+','B','C'])),
    )
    summary_text = (
        f"Total Results: {stats['total']}  |  "
        f"Average Marks: {round(stats['avg_marks'] or 0, 2)}  |  "
        f"Pass Count: {stats['pass_count']}"
    )
    elements.append(Paragraph(summary_text, styles['Normal']))
    elements.append(Spacer(1, 12))

    # Table of results (latest 200)
    results = Result.objects.select_related('student', 'subject').order_by('-exam_date')[:200]
    table_data = [['Student', 'Subject', 'Sem', 'Marks', 'Max', '%', 'Grade', 'Date']]
    for r in results:
        table_data.append([
            r.student.username[:15],
            r.subject.code,
            str(r.subject.semester),
            str(r.marks_obtained),
            str(r.max_marks),
            f"{r.percentage}%",
            r.grade,
            str(r.exam_date),
        ])

    t = Table(table_data, repeatRows=1)
    t.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor('#0d6efd')),
        ('TEXTCOLOR',  (0,0), (-1,0), colors.white),
        ('FONTNAME',   (0,0), (-1,0), 'Helvetica-Bold'),
        ('FONTSIZE',   (0,0), (-1,-1), 8),
        ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor('#f8f9fa')]),
        ('GRID',       (0,0), (-1,-1), 0.5, colors.grey),
        ('ALIGN',      (0,0), (-1,-1), 'CENTER'),
    ]))
    elements.append(t)

    doc.build(elements)
    pdf = buffer.getvalue()
    buffer.close()


    # Email the report to the requesting admin as an attachment (secondary objective)
    if request.user.email:
        from django.core.mail import EmailMessage
        name = request.user.get_full_name() or request.user.username
        body = "Dear " + name + ",\n\nPlease find your EduPulse performance report attached.\n\nEduPulse System"
        em = EmailMessage(
            subject="[EduPulse] Performance Report",
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[request.user.email],
        )
        em.attach("edupulse_report.pdf", pdf, "application/pdf")
        em.send(fail_silently=True)


    response = HttpResponse(pdf, content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="edupulse_report.pdf"'
    return response


# ─────────────────────────────────────────────────────────────────────────────
# EDIT USER
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def edit_user(request, user_id):
    """Edit an existing user's profile details."""
    user_obj = get_object_or_404(User, id=user_id)
    profile  = user_obj.profile

    if request.method == 'POST':
        user_obj.first_name = request.POST.get('first_name', '').strip()
        user_obj.last_name  = request.POST.get('last_name', '').strip()
        user_obj.email      = request.POST.get('email', '').strip()
        user_obj.save()

        profile.role       = request.POST.get('role', profile.role)
        profile.department = request.POST.get('department', '').strip()
        profile.phone      = request.POST.get('phone', '').strip()
        profile.save()

        new_pw = request.POST.get('new_password', '').strip()
        if new_pw:
            user_obj.set_password(new_pw)
            user_obj.save()

        messages.success(request, f"User '{user_obj.username}' updated successfully.")
        return redirect('user_list')

    return render(request, 'admin_panel/edit_user.html', {
        'user_obj': user_obj,
        'profile':  profile,
        'roles':    Profile.ROLE_CHOICES,
    })


# ─────────────────────────────────────────────────────────────────────────────
# RESULT LIST & DELETE (Admin)
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def result_list(request):
    """Paginated, filterable list of all results for the admin."""
    from django.core.paginator import Paginator

    qs = Result.objects.select_related('student', 'subject', 'subject__batch').order_by('-exam_date')

    # Filters
    batch_id   = request.GET.get('batch', '')
    semester   = request.GET.get('semester', '')
    subject_id = request.GET.get('subject', '')
    grade      = request.GET.get('grade', '')
    search     = request.GET.get('q', '').strip()

    if batch_id:
        qs = qs.filter(subject__batch_id=batch_id)
    if semester:
        qs = qs.filter(subject__semester=semester)
    if subject_id:
        qs = qs.filter(subject_id=subject_id)
    if grade:
        qs = qs.filter(grade=grade)
    if search:
        qs = qs.filter(student__username__icontains=search)

    paginator = Paginator(qs, 25)
    page      = request.GET.get('page', 1)
    results   = paginator.get_page(page)

    return render(request, 'admin_panel/result_list.html', {
        'results':   results,
        'batches':   Batch.objects.all(),
        'subjects':  Subject.objects.all(),
        'grades':    ['O', 'A+', 'A', 'B+', 'B', 'C', 'F'],
        'semesters': range(1, 9),
        'batch_id':   batch_id,
        'semester':   semester,
        'subject_id': subject_id,
        'grade':      grade,
        'search':     search,
        'total':      paginator.count,
    })


@admin_required
def delete_result(request, result_id):
    """Delete a single result record."""
    result = get_object_or_404(Result, id=result_id)
    if request.method == 'POST':
        info = f"{result.student.username} – {result.subject.code}"
        result.delete()
        messages.success(request, f"Result deleted: {info}")
    return redirect('result_list')


# ─────────────────────────────────────────────────────────────────────────────
# DOWNLOAD SAMPLE CSV TEMPLATE
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def download_sample_csv(request):
    """Returns a sample CSV file showing the required upload format."""
    students = User.objects.filter(profile__role='student').values_list('username', flat=True)[:3]
    subjects = Subject.objects.values_list('code', flat=True)[:2]

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="sample_upload_template.csv"'
    writer = csv.writer(response)
    writer.writerow(['username', 'subject_code', 'marks_obtained', 'max_marks', 'exam_date'])

    # Write real usernames/codes so it's immediately usable
    student_list = list(students) or ['student01', 'student02', 'student03']
    subject_list = list(subjects) or ['CS101', 'CS201']
    for s in student_list:
        for sub in subject_list:
            writer.writerow([s, sub, '', '100', '2024-11-15'])

    writer.writerow(['# Fill in marks_obtained column above. Date format: YYYY-MM-DD'])
    return response


# ─────────────────────────────────────────────────────────────────────────────
# DELETE BATCH
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def delete_batch(request, batch_id):
    batch = get_object_or_404(Batch, id=batch_id)
    if request.method == 'POST':
        name = batch.name
        batch.delete()
        messages.success(request, f"Batch '{name}' deleted.")
    return redirect('batch_list')


# ─────────────────────────────────────────────────────────────────────────────
# DELETE SUBJECT
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def delete_subject(request, subject_id):
    subject = get_object_or_404(Subject, id=subject_id)
    if request.method == 'POST':
        code = subject.code
        subject.delete()
        messages.success(request, f"Subject '{code}' deleted.")
    return redirect('subject_list')


# ─────────────────────────────────────────────────────────────────────────────
# ADD SINGLE RESULT  (Admin – manual entry form)
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def add_result(request):
    """Form to manually enter a single result record."""
    students = User.objects.filter(profile__role='student').order_by('username')
    subjects = Subject.objects.select_related('batch').order_by('semester', 'code')

    if request.method == 'POST':
        student_id  = request.POST.get('student')
        subject_id  = request.POST.get('subject')
        marks       = request.POST.get('marks_obtained', '')
        max_marks   = request.POST.get('max_marks', '100')
        exam_date   = request.POST.get('exam_date')

        errors = []
        try:
            student = User.objects.get(id=student_id, profile__role='student')
        except User.DoesNotExist:
            errors.append("Invalid student selected.")
            student = None

        try:
            subject = Subject.objects.get(id=subject_id)
        except Subject.DoesNotExist:
            errors.append("Invalid subject selected.")
            subject = None

        try:
            from decimal import Decimal, InvalidOperation
            marks_d = Decimal(marks)
            max_d   = Decimal(max_marks)
            if marks_d < 0:
                errors.append("Marks cannot be negative.")
            if marks_d > max_d:
                errors.append(f"Marks ({marks_d}) cannot exceed max marks ({max_d}).")
        except InvalidOperation:
            errors.append("Marks must be a valid number.")
            marks_d = max_d = None

        if not exam_date:
            errors.append("Exam date is required.")

        if not errors and student and subject:
            from datetime import datetime
            try:
                ed = datetime.strptime(exam_date, '%Y-%m-%d').date()
                if Result.objects.filter(student=student, subject=subject, exam_date=ed).exists():
                    errors.append(f"Result already exists for {student.username} in {subject.code} on {ed}.")
                else:
                    Result.objects.create(
                        student=student, subject=subject,
                        marks_obtained=marks_d, max_marks=max_d,
                        exam_date=ed, uploaded_by=request.user
                    )
                    messages.success(request, f"Result added: {student.username} – {subject.code} – {marks_d}/{max_d}")
                    return redirect('result_list')
            except ValueError:
                errors.append("Invalid date format. Use YYYY-MM-DD.")

        for e in errors:
            messages.error(request, e)

    return render(request, 'admin_panel/add_result.html', {
        'students': students,
        'subjects': subjects,
    })


# ─────────────────────────────────────────────────────────────────────────────
# EXCEL (.xlsx) EXPORT
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def export_results_xlsx(request):
    """Exports all results as a formatted Excel (.xlsx) file using openpyxl."""
    import io
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    from openpyxl.utils import get_column_letter

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "EduPulse Results"

    # Header style
    header_font  = Font(name='Calibri', bold=True, color='FFFFFF', size=11)
    header_fill  = PatternFill(fill_type='solid', fgColor='0D6EFD')
    center_align = Alignment(horizontal='center', vertical='center')
    thin_border  = Border(
        left=Side(style='thin'), right=Side(style='thin'),
        top=Side(style='thin'),  bottom=Side(style='thin')
    )

    headers = ['#', 'Student Username', 'Full Name', 'Subject Code',
               'Subject Name', 'Semester', 'Batch', 'Marks', 'Max Marks',
               'Percentage', 'Grade', 'Exam Date', 'Uploaded At']
    ws.append(headers)

    for col_num, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col_num)
        cell.font      = header_font
        cell.fill      = header_fill
        cell.alignment = center_align
        cell.border    = thin_border

    # Grade fill colours
    grade_fills = {
        'O':  'D4EDDA', 'A+': 'D4EDDA', 'A':  'D1ECF1',
        'B+': 'CCE5FF', 'B':  'CCE5FF', 'C':  'FFF3CD', 'F': 'F8D7DA',
    }

    results = (Result.objects
               .select_related('student', 'subject', 'subject__batch')
               .order_by('subject__semester', 'subject__code', 'student__username'))

    for idx, r in enumerate(results, 1):
        row = [
            idx,
            r.student.username,
            r.student.get_full_name() or '—',
            r.subject.code,
            r.subject.name,
            r.subject.semester,
            r.subject.batch.name,
            float(r.marks_obtained),
            float(r.max_marks),
            f"{r.percentage}%",
            r.grade,
            str(r.exam_date),
            str(r.uploaded_at.strftime('%d %b %Y %H:%M')),
        ]
        ws.append(row)

        # Grade background colour
        fill_colour = grade_fills.get(r.grade, 'FFFFFF')
        row_fill = PatternFill(fill_type='solid', fgColor=fill_colour)
        for col in range(1, len(headers) + 1):
            cell = ws.cell(row=idx + 1, column=col)
            cell.fill   = row_fill
            cell.border = thin_border
            cell.alignment = Alignment(vertical='center')

    # Auto-fit column widths
    col_widths = [5, 18, 20, 14, 30, 10, 20, 8, 10, 12, 8, 12, 18]
    for i, width in enumerate(col_widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = width

    ws.row_dimensions[1].height = 22
    ws.freeze_panes = 'A2'   # Freeze header row

    # Add a Summary sheet
    ws2 = wb.create_sheet(title="Summary")
    ws2.append(['EduPulse – Performance Summary'])
    ws2.cell(1,1).font = Font(bold=True, size=14)
    ws2.append([])
    ws2.append(['Total Results',   Result.objects.count()])
    from django.db.models import Avg, Count, Q
    stats = Result.objects.aggregate(
        avg=Avg('marks_obtained'),
        pass_count=Count('id', filter=Q(grade__in=['O','A+','A','B+','B','C'])),
    )
    ws2.append(['Average Marks',   round(stats['avg'] or 0, 2)])
    ws2.append(['Pass Count',      stats['pass_count']])
    ws2.append(['Fail Count',      Result.objects.count() - stats['pass_count']])
    ws2.append(['Pass Rate',       f"{round((stats['pass_count'] / max(Result.objects.count(),1)) * 100, 1)}%"])

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="edupulse_results.xlsx"'
    return response


# ─────────────────────────────────────────────────────────────────────────────
# EDIT BATCH
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def edit_batch(request, batch_id):
    batch = get_object_or_404(Batch, id=batch_id)
    if request.method == 'POST':
        batch.name       = request.POST.get('name', '').strip()
        batch.department = request.POST.get('department', '').strip()
        try:
            batch.start_year = int(request.POST.get('start_year', batch.start_year))
            batch.end_year   = int(request.POST.get('end_year',   batch.end_year))
        except ValueError:
            messages.error(request, "Years must be valid numbers.")
            return render(request, 'admin_panel/edit_batch.html', {'batch': batch})
        batch.save()
        messages.success(request, f"Batch '{batch.name}' updated.")
        return redirect('batch_list')
    return render(request, 'admin_panel/edit_batch.html', {'batch': batch})


# ─────────────────────────────────────────────────────────────────────────────
# EDIT SUBJECT
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def edit_subject(request, subject_id):
    subject   = get_object_or_404(Subject, id=subject_id)
    batches   = Batch.objects.all()
    faculties = User.objects.filter(profile__role='faculty')
    if request.method == 'POST':
        subject.name     = request.POST.get('name', '').strip()
        subject.code     = request.POST.get('code', '').strip()
        subject.semester = int(request.POST.get('semester', subject.semester))
        subject.batch_id = int(request.POST.get('batch', subject.batch_id))
        fac_id = request.POST.get('faculty', '') or None
        subject.faculty_id = int(fac_id) if fac_id else None
        subject.save()
        messages.success(request, f"Subject '{subject.code}' updated.")
        return redirect('subject_list')
    return render(request, 'admin_panel/edit_subject.html', {
        'subject': subject, 'batches': batches,
        'faculties': faculties, 'semesters': range(1, 9),
    })


# ─────────────────────────────────────────────────────────────────────────────
# EDIT RESULT  (correct marks after upload)
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def edit_result(request, result_id):
    result = get_object_or_404(Result, id=result_id)
    if request.method == 'POST':
        try:
            from decimal import Decimal, InvalidOperation
            marks   = Decimal(request.POST.get('marks_obtained', ''))
            max_m   = Decimal(request.POST.get('max_marks', '100'))
            if marks < 0:
                raise ValueError("Marks cannot be negative.")
            if marks > max_m:
                raise ValueError(f"Marks ({marks}) cannot exceed max marks ({max_m}).")
            result.marks_obtained = marks
            result.max_marks      = max_m
            result.exam_date      = request.POST.get('exam_date', result.exam_date)
            result.save()   # triggers grade recompute
            messages.success(request,
                f"Result updated: {result.student.username} – {result.subject.code} → {marks}/{max_m} ({result.grade})")
            return redirect('result_list')
        except (ValueError, InvalidOperation) as e:
            messages.error(request, str(e))
    return render(request, 'admin_panel/edit_result.html', {'result': result})


# ─────────────────────────────────────────────────────────────────────────────
# BULK DELETE RESULTS  (from result_list checkbox selection)
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def bulk_delete_results(request):
    if request.method == 'POST':
        ids = request.POST.getlist('result_ids')
        if ids:
            count, _ = Result.objects.filter(id__in=ids).delete()
            messages.success(request, f"{count} result{{ 's' if count != 1 else '' }} deleted.")
        else:
            messages.warning(request, "No results selected.")
    return redirect('result_list')


# ─────────────────────────────────────────────────────────────────────────────
# ADMIN SETTINGS PAGE  (alert threshold, etc.)
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def admin_settings(request):
    """Simple settings page — shows current config and links to change them."""
    from django.conf import settings as django_settings
    context = {
        'threshold':     getattr(django_settings, 'PERFORMANCE_ALERT_THRESHOLD', 40),
        'email_backend': django_settings.EMAIL_BACKEND,
        'from_email':    django_settings.DEFAULT_FROM_EMAIL,
        'debug':         django_settings.DEBUG,
        'db_path':       str(django_settings.DATABASES['default']['NAME']),
        'total_results': Result.objects.count(),
        'total_users':   User.objects.count(),
    }
    return render(request, 'admin_panel/settings.html', context)


# ─────────────────────────────────────────────────────────────────────────────
# TOP STUDENTS LEADERBOARD  (Admin widget / standalone page)
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def leaderboard(request):
    """
    Top 20 students ranked by average marks across all their results.
    Filterable by batch and semester.
    """
    from django.db.models import Avg, Count, Q

    batch_id  = request.GET.get('batch', '')
    semester  = request.GET.get('semester', '')

    qs = Result.objects.all()
    if batch_id:
        qs = qs.filter(subject__batch_id=batch_id)
    if semester:
        qs = qs.filter(subject__semester=semester)

    leaderboard_qs = (
        qs.values('student__id', 'student__username',
                  'student__first_name', 'student__last_name')
          .annotate(
              avg_marks=Avg('marks_obtained'),
              total_subjects=Count('id'),
              pass_count=Count('id', filter=Q(grade__in=['O','A+','A','B+','B','C'])),
          )
          .order_by('-avg_marks')[:20]
    )

    return render(request, 'admin_panel/leaderboard.html', {
        'leaderboard': leaderboard_qs,
        'batches':     Batch.objects.all(),
        'semesters':   range(1, 9),
        'batch_id':    batch_id,
        'semester':    semester,
    })


# ─────────────────────────────────────────────────────────────────────────────
# DOWNLOAD SAMPLE EXCEL TEMPLATE
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def download_sample_xlsx(request):
    """Returns a pre-filled Excel (.xlsx) upload template."""
    import io
    import openpyxl
    from openpyxl.styles import Font, PatternFill, Alignment

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Results Upload Template"

    # Header row
    headers = ['username', 'subject_code', 'marks_obtained', 'max_marks', 'exam_date']
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = Font(bold=True, color='FFFFFF')
        cell.fill = PatternFill(fill_type='solid', fgColor='0D6EFD')
        cell.alignment = Alignment(horizontal='center')

    # Pre-fill with actual student usernames and subject codes
    students = User.objects.filter(profile__role='student').values_list('username', flat=True)[:5]
    subjects = Subject.objects.values_list('code', flat=True)[:3]

    student_list = list(students) or ['student01', 'student02', 'student03']
    subject_list = list(subjects) or ['CS101', 'CS201', 'CS301']

    row = 2
    for username in student_list:
        for code in subject_list:
            ws.cell(row=row, column=1, value=username)
            ws.cell(row=row, column=2, value=code)
            ws.cell(row=row, column=3, value='')     # marks_obtained — to be filled
            ws.cell(row=row, column=4, value=100)
            ws.cell(row=row, column=5, value='2024-11-15')
            row += 1

    # Notes sheet
    ws2 = wb.create_sheet(title="Instructions")
    notes = [
        ("Column", "Description", "Required?"),
        ("username", "Must match an existing Student account in EduPulse", "YES"),
        ("subject_code", "Must match an existing Subject code (e.g. CS301)", "YES"),
        ("marks_obtained", "Numeric value, must be 0 ≤ marks ≤ max_marks", "YES"),
        ("max_marks", "Numeric, default 100 if left blank", "NO"),
        ("exam_date", "Format: YYYY-MM-DD (e.g. 2024-11-15)", "YES"),
        ("", "", ""),
        ("Note:", "Only fill the marks_obtained column. Other columns are pre-filled.", ""),
        ("Note:", "Duplicate entries (same student + subject + date) are skipped.", ""),
        ("Note:", "Grades are computed automatically — do not add a grade column.", ""),
    ]
    for r, (a, b, c) in enumerate(notes, 1):
        ws2.cell(row=r, column=1, value=a).font = Font(bold=(r == 1))
        ws2.cell(row=r, column=2, value=b)
        ws2.cell(row=r, column=3, value=c)

    ws2.column_dimensions['A'].width = 18
    ws2.column_dimensions['B'].width = 60
    ws2.column_dimensions['C'].width = 12

    # Auto-fit columns on main sheet
    for col_width, col_letter in zip([15, 15, 16, 12, 14], ['A','B','C','D','E']):
        ws.column_dimensions[col_letter].width = col_width
    ws.row_dimensions[1].height = 20

    buffer = io.BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    response = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="sample_upload_template.xlsx"'
    return response


# ─────────────────────────────────────────────────────────────────────────────
# SUBJECT-WISE TOPPERS  (widget data for dashboards)
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def toppers_view(request):
    """Shows the top scorer for each subject."""
    from django.db.models import Max, OuterRef, Subquery

    subjects = Subject.objects.select_related('batch').order_by('semester', 'code')
    batch_id = request.GET.get('batch', '')
    if batch_id:
        subjects = subjects.filter(batch_id=batch_id)

    toppers = []
    for subj in subjects:
        top = (Result.objects
                     .filter(subject=subj)
                     .select_related('student')
                     .order_by('-marks_obtained')
                     .first())
        if top:
            toppers.append({
                'subject':  subj,
                'student':  top.student,
                'marks':    top.marks_obtained,
                'max':      top.max_marks,
                'pct':      top.percentage,
                'grade':    top.grade,
                'color':    top.grade_color,
            })

    return render(request, 'admin_panel/toppers.html', {
        'toppers':  toppers,
        'batches':  Batch.objects.all(),
        'batch_id': batch_id,
    })


# ─────────────────────────────────────────────────────────────────────────────
# DEPARTMENT PASS RATE SUMMARY  (HOD-level summary table)
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def pass_rate_summary(request):
    """Subject-by-subject pass rate table — easy to compare at a glance."""
    from django.db.models import Count, Q, Avg

    batch_id = request.GET.get('batch', '')
    semester = request.GET.get('semester', '')

    subjects = Subject.objects.select_related('batch', 'faculty').order_by('semester', 'code')
    if batch_id:
        subjects = subjects.filter(batch_id=batch_id)
    if semester:
        subjects = subjects.filter(semester=semester)

    summary = []
    for subj in subjects:
        qs    = Result.objects.filter(subject=subj)
        total = qs.count()
        if total == 0:
            continue
        passed  = qs.filter(grade__in=['O','A+','A','B+','B','C']).count()
        avg     = qs.aggregate(avg=Avg('marks_obtained'))['avg']
        top     = qs.order_by('-marks_obtained').first()
        summary.append({
            'subject':   subj,
            'total':     total,
            'passed':    passed,
            'failed':    total - passed,
            'pass_rate': round((passed / total * 100), 1),
            'avg':       round(float(avg or 0), 1),
            'top_score': float(top.marks_obtained) if top else 0,
        })

    return render(request, 'admin_panel/pass_rate_summary.html', {
        'summary':   summary,
        'batches':   Batch.objects.all(),
        'semesters': range(1, 9),
        'batch_id':  batch_id,
        'semester':  semester,
    })


# ─────────────────────────────────────────────────────────────────────────────
# AUDIT LOG PAGE
# ─────────────────────────────────────────────────────────────────────────────
@admin_required
def audit_log_view(request):
    """Shows recent system activity — who did what and when."""
    from core.models import AuditLog
    from django.core.paginator import Paginator

    logs = AuditLog.objects.select_related('user').order_by('-timestamp')
    action_filter = request.GET.get('action', '')
    if action_filter:
        logs = logs.filter(action=action_filter)

    paginator = Paginator(logs, 30)
    page      = paginator.get_page(request.GET.get('page', 1))

    from core.models import AuditLog as AL
    return render(request, 'admin_panel/audit_log.html', {
        'logs':          page,
        'action_filter': action_filter,
        'action_choices': AL.ACTION_CHOICES,
        'total':          paginator.count,
    })


# ─────────────────────────────────────────────────────────────────────────────
# SUBJECT TOPPERS  (widget data for HOD + Faculty dashboards)
# ─────────────────────────────────────────────────────────────────────────────
@staff_required
def subject_toppers(request):
    """Shows top scorer for each subject."""
    from django.db.models import Max
    from core.models import AuditLog

    batch_id = request.GET.get('batch', '')
    subjects_qs = Subject.objects.select_related('batch', 'faculty')
    if batch_id:
        subjects_qs = subjects_qs.filter(batch_id=batch_id)

    # For each subject, find the top scorer
    toppers = []
    for subject in subjects_qs:
        top = (Result.objects
               .filter(subject=subject)
               .select_related('student')
               .order_by('-marks_obtained')
               .first())
        if top:
            toppers.append({
                'subject': subject,
                'student': top.student,
                'marks':   top.marks_obtained,
                'max':     top.max_marks,
                'pct':     top.percentage,
                'grade':   top.grade,
            })

    return render(request, 'admin_panel/subject_toppers.html', {
        'toppers': toppers,
        'batches': Batch.objects.all(),
        'batch_id': batch_id,
    })

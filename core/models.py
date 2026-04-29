"""
core/models.py  –  EduPulse Database Schema
5 tables as specified in synopsis Section 06.
"""

from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator


class Profile(models.Model):
    ROLE_CHOICES = [
        ('admin',   'Admin'),
        ('faculty', 'Faculty'),
        ('hod',     'HOD / Management'),
        ('student', 'Student'),
    ]
    user       = models.OneToOneField(User, on_delete=models.CASCADE, related_name='profile')
    role       = models.CharField(max_length=20, choices=ROLE_CHOICES)
    department = models.CharField(max_length=100, blank=True, null=True)
    phone      = models.CharField(max_length=15, blank=True, null=True)

    def __str__(self):
        return f"{self.user.username} ({self.get_role_display()})"

    class Meta:
        verbose_name = "User Profile"
        verbose_name_plural = "User Profiles"


class Batch(models.Model):
    name       = models.CharField(max_length=100, unique=True)
    department = models.CharField(max_length=100)
    start_year = models.IntegerField(validators=[MinValueValidator(2000), MaxValueValidator(2100)])
    end_year   = models.IntegerField(validators=[MinValueValidator(2000), MaxValueValidator(2100)])

    def __str__(self):
        return self.name

    class Meta:
        verbose_name_plural = "Batches"
        ordering = ['-start_year']


class Subject(models.Model):
    SEMESTER_CHOICES = [(i, f"Semester {i}") for i in range(1, 9)]

    name     = models.CharField(max_length=200)
    code     = models.CharField(max_length=20, unique=True)
    semester = models.IntegerField(choices=SEMESTER_CHOICES)
    faculty  = models.ForeignKey(User, on_delete=models.SET_NULL,
                                 null=True, blank=True,
                                 related_name='taught_subjects',
                                 limit_choices_to={'profile__role': 'faculty'})
    batch    = models.ForeignKey(Batch, on_delete=models.CASCADE,
                                 related_name='subjects')

    def __str__(self):
        return f"{self.code} – {self.name} (Sem {self.semester})"

    class Meta:
        ordering = ['semester', 'code']


class Result(models.Model):
    GRADE_CHOICES = [
        ('O',  'Outstanding (O)'),
        ('A+', 'Excellent (A+)'),
        ('A',  'Very Good (A)'),
        ('B+', 'Good (B+)'),
        ('B',  'Above Average (B)'),
        ('C',  'Satisfactory (C)'),
        ('F',  'Fail (F)'),
    ]

    student        = models.ForeignKey(User, on_delete=models.CASCADE,
                                       related_name='results',
                                       limit_choices_to={'profile__role': 'student'})
    subject        = models.ForeignKey(Subject, on_delete=models.CASCADE,
                                       related_name='results')
    marks_obtained = models.DecimalField(max_digits=5, decimal_places=2,
                                         validators=[MinValueValidator(0)])
    max_marks      = models.DecimalField(max_digits=5, decimal_places=2,
                                         default=100,
                                         validators=[MinValueValidator(1)])
    grade          = models.CharField(max_length=5, choices=GRADE_CHOICES, blank=True)
    exam_date      = models.DateField()
    uploaded_by    = models.ForeignKey(User, on_delete=models.SET_NULL,
                                       null=True, blank=True,
                                       related_name='uploaded_results')
    uploaded_at    = models.DateTimeField(auto_now_add=True)

    @property
    def compute_grade(self):
        """Computes grade from percentage. Used by templates and save()."""
        if not self.max_marks or self.max_marks == 0:
            return 'F'
        pct = (float(self.marks_obtained) / float(self.max_marks)) * 100
        if pct >= 90:   return 'O'
        elif pct >= 80: return 'A+'
        elif pct >= 70: return 'A'
        elif pct >= 60: return 'B+'
        elif pct >= 50: return 'B'
        elif pct >= 40: return 'C'
        else:           return 'F'

    @property
    def percentage(self):
        """Returns marks as a percentage (float)."""
        if not self.max_marks or self.max_marks == 0:
            return 0.0
        return round((float(self.marks_obtained) / float(self.max_marks)) * 100, 2)

    @property
    def grade_color(self):
        """Bootstrap color class for the grade badge."""
        colors = {'O': 'success', 'A+': 'success', 'A': 'primary',
                  'B+': 'info', 'B': 'info', 'C': 'warning', 'F': 'danger'}
        return colors.get(self.grade or self.compute_grade, 'secondary')

    def save(self, *args, **kwargs):
        self.grade = self.compute_grade
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.student.username} | {self.subject.code} | {self.marks_obtained}/{self.max_marks} ({self.grade})"

    class Meta:
        ordering = ['-exam_date']
        constraints = [
            models.UniqueConstraint(
                fields=['student', 'subject', 'exam_date'],
                name='unique_student_subject_exam'
            )
        ]


# ─────────────────────────────────────────────────────────────────────────────
# AUDIT LOG — tracks every important action for accountability
# ─────────────────────────────────────────────────────────────────────────────
class AuditLog(models.Model):
    ACTION_CHOICES = [
        ('upload',   'CSV/Excel Upload'),
        ('add',      'Result Added'),
        ('edit',     'Result Edited'),
        ('delete',   'Result Deleted'),
        ('login',    'User Login'),
        ('logout',   'User Logout'),
        ('create',   'User Created'),
        ('export',   'Report Exported'),
        ('bulk_del', 'Bulk Delete'),
    ]
    user       = models.ForeignKey(User, on_delete=models.SET_NULL,
                                   null=True, related_name='audit_logs')
    action     = models.CharField(max_length=20, choices=ACTION_CHOICES)
    detail     = models.TextField()                       # Human-readable description
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp  = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Audit Log'

    def __str__(self):
        return f"{self.user} — {self.get_action_display()} @ {self.timestamp:%d %b %Y %H:%M}"


# ─────────────────────────────────────────────────────────────────────────────
# NOTIFICATION — in-app alerts shown in the topbar bell
# ─────────────────────────────────────────────────────────────────────────────
class Notification(models.Model):
    TYPE_CHOICES = [
        ('alert',   'Performance Alert'),
        ('upload',  'Upload Complete'),
        ('info',    'Information'),
        ('warning', 'Warning'),
    ]
    recipient   = models.ForeignKey(User, on_delete=models.CASCADE,
                                    related_name='notifications')
    title       = models.CharField(max_length=200)
    message     = models.TextField()
    notif_type  = models.CharField(max_length=20, choices=TYPE_CHOICES,
                                   default='info')
    is_read     = models.BooleanField(default=False)
    created_at  = models.DateTimeField(auto_now_add=True)
    link        = models.CharField(max_length=200, blank=True,
                                   default='/student/')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"→ {self.recipient.username}: {self.title}"


# ─────────────────────────────────────────────────────────────────────────────
# AUDIT LOG — tracks who did what and when

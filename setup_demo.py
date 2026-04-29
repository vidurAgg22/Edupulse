"""
setup_demo.py  –  Run this ONCE to create demo users and seed data.
Usage:  python setup_demo.py
"""

import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'edupulse.settings')
django.setup()

from django.contrib.auth.models import User
from core.models import Profile, Batch, Subject, Result
from datetime import date
from decimal import Decimal


def create_user(username, password, role, first='', last='', email='', dept='CSE'):
    if User.objects.filter(username=username).exists():
        print(f"  [skip] {username} already exists")
        return User.objects.get(username=username)
    u = User.objects.create_user(username, email=email or f"{username}@edupulse.edu",
                                  password=password, first_name=first, last_name=last)
    Profile.objects.create(user=u, role=role, department=dept)
    print(f"  [ok]   Created {role}: {username}")
    return u


print("\n=== EduPulse Demo Setup ===\n")

# ── Users ────────────────────────────────────────────────────────────────────
print("Creating users...")
admin   = create_user('admin',    'admin123',    'admin',   'Admin',   'User',  dept='Administration')
faculty1= create_user('prof_sharma','fac123',   'faculty', 'Ramesh',  'Sharma', dept='CSE')
faculty2= create_user('prof_gupta', 'fac123',   'faculty', 'Priya',   'Gupta',  dept='CSE')
hod     = create_user('hod_cse',  'hod123',    'hod',     'Dr. Arun','Mehta',  dept='CSE')
students = []
for i in range(1, 11):
    s = create_user(f'student{i:02d}', 'stu123', 'student',
                    f'Student', f'No{i}', dept='CSE')
    students.append(s)

# ── Batches ───────────────────────────────────────────────────────────────────
print("\nCreating batches...")
batch, _ = Batch.objects.get_or_create(
    name='CSE 2022-2026',
    defaults=dict(department='CSE', start_year=2022, end_year=2026)
)
print(f"  [ok] Batch: {batch.name}")

# ── Subjects ──────────────────────────────────────────────────────────────────
print("\nCreating subjects...")
subjects_data = [
    ('CS101', 'Programming Fundamentals',       1, faculty1),
    ('CS102', 'Digital Logic Design',           1, faculty2),
    ('CS201', 'Data Structures & Algorithms',   2, faculty1),
    ('CS202', 'Object Oriented Programming',    2, faculty2),
    ('CS301', 'Database Management Systems',    3, faculty1),
    ('CS302', 'Operating Systems',              3, faculty2),
]
subjs = []
for code, name, sem, fac in subjects_data:
    s, created = Subject.objects.get_or_create(
        code=code,
        defaults=dict(name=name, semester=sem, faculty=fac, batch=batch)
    )
    subjs.append(s)
    print(f"  [{'ok' if created else 'skip'}] {code} – {name}")

# ── Results ───────────────────────────────────────────────────────────────────
print("\nSeeding results...")
import random
random.seed(42)
exam_dates = [date(2023, 11, 15), date(2024, 4, 20), date(2024, 11, 18)]
count = 0
for student in students:
    for subject in subjs:
        ed = exam_dates[subject.semester % len(exam_dates)]
        if Result.objects.filter(student=student, subject=subject, exam_date=ed).exists():
            continue
        marks = Decimal(str(random.randint(25, 98)))
        Result.objects.create(
            student=student, subject=subject,
            marks_obtained=marks, max_marks=Decimal('100'),
            exam_date=ed, uploaded_by=admin
        )
        count += 1

print(f"  [ok] {count} result records created")

print("\n=== Setup Complete ===")
print("\nLogin credentials:")
print("  Admin:   admin     / admin123")
print("  Faculty: prof_sharma / fac123")
print("  HOD:     hod_cse  / hod123")
print("  Student: student01 / stu123  (through student10)")
print("\nRun:  python manage.py runserver")
print("Open: http://127.0.0.1:8000/\n")

"""
Management command: python manage.py seed_demo
Re-runs the demo seeder cleanly. Useful after resetting the database.
"""
from django.core.management.base import BaseCommand
import subprocess, sys

class Command(BaseCommand):
    help = 'Seeds the database with demo users, batches, subjects, and results'

    def handle(self, *args, **options):
        self.stdout.write(self.style.NOTICE('Seeding demo data...'))
        # Import and run the same logic as setup_demo.py
        from django.contrib.auth.models import User
        from core.models import Profile, Batch, Subject, Result
        from datetime import date
        from decimal import Decimal
        import random

        def make_user(username, password, role, first='', last='', dept='CSE'):
            if User.objects.filter(username=username).exists():
                self.stdout.write(f'  skip: {username}')
                return User.objects.get(username=username)
            u = User.objects.create_user(username,
                email=f'{username}@edupulse.edu', password=password,
                first_name=first, last_name=last)
            Profile.objects.create(user=u, role=role, department=dept)
            self.stdout.write(self.style.SUCCESS(f'  created {role}: {username}'))
            return u

        admin    = make_user('admin',       'admin123', 'admin',   'Admin',  'User',  'Administration')
        fac1     = make_user('prof_sharma', 'fac123',   'faculty', 'Ramesh', 'Sharma')
        fac2     = make_user('prof_gupta',  'fac123',   'faculty', 'Priya',  'Gupta')
        hod      = make_user('hod_cse',     'hod123',   'hod',     'Dr. Arun','Mehta')
        students = [make_user(f'student{i:02d}', 'stu123', 'student', 'Student', f'No{i}') for i in range(1,11)]

        batch, _ = Batch.objects.get_or_create(
            name='CSE 2022-2026',
            defaults=dict(department='CSE', start_year=2022, end_year=2026))

        subjects_data = [
            ('CS101','Programming Fundamentals',1,fac1),
            ('CS102','Digital Logic Design',1,fac2),
            ('CS201','Data Structures & Algorithms',2,fac1),
            ('CS202','Object Oriented Programming',2,fac2),
            ('CS301','Database Management Systems',3,fac1),
            ('CS302','Operating Systems',3,fac2),
        ]
        subjs = []
        for code, name, sem, fac in subjects_data:
            s, _ = Subject.objects.get_or_create(code=code,
                defaults=dict(name=name, semester=sem, faculty=fac, batch=batch))
            subjs.append(s)

        random.seed(42)
        exam_dates = [date(2023,11,15), date(2024,4,20), date(2024,11,18)]
        count = 0
        for student in students:
            for subject in subjs:
                ed = exam_dates[subject.semester % len(exam_dates)]
                if not Result.objects.filter(student=student, subject=subject, exam_date=ed).exists():
                    Result.objects.create(student=student, subject=subject,
                        marks_obtained=Decimal(str(random.randint(25,98))),
                        max_marks=Decimal('100'), exam_date=ed, uploaded_by=admin)
                    count += 1

        self.stdout.write(self.style.SUCCESS(f'\nDone! {count} results created.'))
        self.stdout.write('\nCredentials:')
        self.stdout.write('  admin / admin123')
        self.stdout.write('  prof_sharma / fac123')
        self.stdout.write('  hod_cse / hod123')
        self.stdout.write('  student01..student10 / stu123')

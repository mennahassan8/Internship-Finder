-- ICP sample / seed data for testing and the demo.
-- Run AFTER schema.sql:   Get-Content src\database\seed.sql | mysql -u root -p
-- Safe to run more than once and on a database that already has other accounts.
-- Every demo account uses the password:  Password123
USE icp_db;

-- ============================================================
-- Rozina Ahmed – users and student profiles
-- ============================================================
-- No fixed IDs: rows are matched by email, so existing accounts are never touched.
INSERT IGNORE INTO users (full_name, email, password_hash, role, account_status) VALUES
  ('Admin User',     'admin@icp.edu',        'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'admin',    'active'),
  ('Maya Chen',      'maya@university.edu',  'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'student',  'active'),
  ('Omar Khaled',    'omar@university.edu',  'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'student',  'active'),
  ('Laila Hassan',   'laila@university.edu', 'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'student',  'suspended'),
  ('Brightworks HR', 'hr@brightworks.com',   'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'employer', 'active'),
  ('Nile Tech HR',   'jobs@niletech.com',    'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'employer', 'active');

-- One profile per demo student (created, or filled in if it already exists).
INSERT INTO student_profiles
  (user_id, university, program, graduation_year, skills, interests, experience_summary)
SELECT user_id, 'Zewail City', 'Computer Science', 2027, 'python, sql, figma',
       'software engineering, UX', 'Built a Flask web app for a course project.'
FROM users WHERE email = 'maya@university.edu'
ON DUPLICATE KEY UPDATE university = 'Zewail City', program = 'Computer Science',
  graduation_year = 2027, skills = 'python, sql, figma', interests = 'software engineering, UX',
  experience_summary = 'Built a Flask web app for a course project.';

INSERT INTO student_profiles (user_id, university, program, graduation_year, skills, interests)
SELECT user_id, 'Zewail City', 'Data Science', 2026, 'python, pandas, machine learning', 'data analysis'
FROM users WHERE email = 'omar@university.edu'
ON DUPLICATE KEY UPDATE university = 'Zewail City', program = 'Data Science',
  graduation_year = 2026, skills = 'python, pandas, machine learning', interests = 'data analysis';

INSERT IGNORE INTO student_profiles (user_id)
SELECT user_id FROM users WHERE email = 'laila@university.edu';

-- ============================================================
-- Fedaa Attia – employer_profiles, opportunities
-- (find the employer with: SELECT user_id FROM users WHERE email = 'hr@brightworks.com')
-- ============================================================

-- ============================================================
-- Menna Hassan – cvs, applications
-- ============================================================

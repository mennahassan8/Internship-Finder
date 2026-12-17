-- Consolidated, idempotent demo seed for ICP (run after src/database/schema.sql).
-- Safe to execute multiple times without duplicates or errors.
USE icp_db;

-- ---------- Users (all demo hashes correspond to the documented demo credential) ----------
INSERT IGNORE INTO users (full_name, email, password_hash, role, account_status) VALUES
  ('Admin User',         'admin@icp.edu',              'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'admin',    'active'),
  ('Maya Chen',          'maya@university.edu',        'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'student',  'active'),
  ('Omar Khaled',        'omar@university.edu',        'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'student',  'active'),
  ('Laila Hassan',       'laila@university.edu',       'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'student',  'suspended'),
  ('Sara Ali',           'sara@example.com',           'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'student',  'active'),
  ('Brightworks HR',     'hr@brightworks.com',         'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'employer', 'active'),
  ('Nile Tech HR',       'jobs@niletech.com',          'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'employer', 'active'),
  ('Delta Logistics HR', 'suspended.hr@example.com',   'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'employer', 'suspended'),
  ('RedSea Media HR',    'rejected.hr@example.com',    'scrypt:32768:8:1$3Ulgm44WIszdBiI6$bf777948ea4410db74f8c681f0c3389722e7e3448a192cf3e32724f9968e5b394167292854fcab6786a53efdeffaedc410b287e4fc0a9eb18b0c970b9d0fdf28', 'employer', 'active');

-- ---------- Student Profiles ----------
INSERT INTO student_profiles
  (user_id, university, program, graduation_year, skills, interests, experience_summary)
SELECT user_id, 'Zewail City', 'Computer Science', 2027, 'Python, SQL, Figma',
       'software engineering, UX', 'Built a Flask web app for a course project.'
FROM users WHERE email = 'maya@university.edu'
ON DUPLICATE KEY UPDATE university = 'Zewail City', program = 'Computer Science',
  graduation_year = 2027, skills = 'Python, SQL, Figma', interests = 'software engineering, UX',
  experience_summary = 'Built a Flask web app for a course project.';

INSERT INTO student_profiles (user_id, university, program, graduation_year, skills, interests)
SELECT user_id, 'Zewail City', 'Data Science', 2026, 'Python, Pandas, Machine Learning', 'data analysis'
FROM users WHERE email = 'omar@university.edu'
ON DUPLICATE KEY UPDATE university = 'Zewail City', program = 'Data Science',
  graduation_year = 2026, skills = 'Python, Pandas, Machine Learning', interests = 'data analysis';

INSERT INTO student_profiles (user_id, university, program, graduation_year, skills, interests)
SELECT user_id, 'Cairo University', 'Software Engineering', 2027, 'Python, HTML, CSS, Git', 'web engineering'
FROM users WHERE email = 'sara@example.com'
ON DUPLICATE KEY UPDATE university = 'Cairo University', program = 'Software Engineering',
  graduation_year = 2027, skills = 'Python, HTML, CSS, Git', interests = 'web engineering';

INSERT IGNORE INTO student_profiles (user_id)
SELECT user_id FROM users WHERE email = 'laila@university.edu';

-- ---------- Employer Profiles (approved, pending, suspended-user approved, rejected) ----------
INSERT INTO employer_profiles
    (user_id, organization_name, website, industry, organization_size,
     location, city, country, organization_type, contact_email, description,
     verification_status)
SELECT user_id, 'Brightworks', 'https://brightworks.example.com',
       'Software & Technology', '51-200', 'Cairo, Egypt', 'Cairo', 'Egypt',
       'National', 'hr@brightworks.com',
       CONCAT('Brightworks is a product studio building learning tools for ',
              'universities. Our software team offers internships, mentorship ',
              'and practical training so students can ship real features.'),
       'approved'
FROM users WHERE email = 'hr@brightworks.com'
ON DUPLICATE KEY UPDATE
    organization_name = 'Brightworks',
    website = 'https://brightworks.example.com',
    industry = 'Software & Technology',
    organization_size = '51-200',
    location = 'Cairo, Egypt',
    city = 'Cairo',
    country = 'Egypt',
    organization_type = 'National',
    contact_email = 'hr@brightworks.com',
    description = CONCAT('Brightworks is a product studio building learning tools for ',
                         'universities. Our software team offers internships, mentorship ',
                         'and practical training so students can ship real features.'),
    verification_status = 'approved';

INSERT INTO employer_profiles
    (user_id, organization_name, website, industry, organization_size,
     location, city, country, organization_type, contact_email, description,
     verification_status)
SELECT user_id, 'NileTech', 'https://niletech.example.com',
       'Information Technology & Services', '11-50', 'Cairo, Egypt', 'Cairo',
       'Egypt', 'Startup', 'jobs@niletech.com',
       CONCAT('NileTech builds cloud platforms for logistics companies across ',
              'North Africa. Our teams in Cairo support customers remotely and ',
              'offer students hands-on experience with real systems.'),
       'pending'
FROM users WHERE email = 'jobs@niletech.com'
ON DUPLICATE KEY UPDATE
    organization_name = 'NileTech',
    website = 'https://niletech.example.com',
    industry = 'Information Technology & Services',
    organization_size = '11-50',
    location = 'Cairo, Egypt',
    city = 'Cairo',
    country = 'Egypt',
    organization_type = 'Startup',
    contact_email = 'jobs@niletech.com',
    description = CONCAT('NileTech builds cloud platforms for logistics companies across ',
                         'North Africa. Our teams in Cairo support customers remotely and ',
                         'offer students hands-on experience with real systems.'),
    verification_status = 'pending';

INSERT INTO employer_profiles
    (user_id, organization_name, website, industry, organization_size,
     location, city, country, organization_type, contact_email, description,
     verification_status)
SELECT user_id, 'Delta Logistics', 'https://deltalogistics.example.com',
       'Logistics & Transportation', '201-500', 'Alexandria, Egypt', 'Alexandria',
       'Egypt', 'National', 'suspended.hr@example.com',
       CONCAT('Delta Logistics provides freight and supply chain services across ',
              'Egypt. Our operations team connects ports and warehouses with ',
              'reliable delivery tracking for enterprise clients.'),
       'approved'
FROM users WHERE email = 'suspended.hr@example.com'
ON DUPLICATE KEY UPDATE
    organization_name = 'Delta Logistics',
    website = 'https://deltalogistics.example.com',
    industry = 'Logistics & Transportation',
    organization_size = '201-500',
    location = 'Alexandria, Egypt',
    city = 'Alexandria',
    country = 'Egypt',
    organization_type = 'National',
    contact_email = 'suspended.hr@example.com',
    description = CONCAT('Delta Logistics provides freight and supply chain services across ',
                         'Egypt. Our operations team connects ports and warehouses with ',
                         'reliable delivery tracking for enterprise clients.'),
    verification_status = 'approved';

INSERT INTO employer_profiles
    (user_id, organization_name, website, industry, organization_size,
     location, city, country, organization_type, contact_email, description,
     verification_status)
SELECT user_id, 'RedSea Media', 'https://redseamedia.example.com',
       'Media & Entertainment', '11-50', 'Giza, Egypt', 'Giza',
       'Egypt', 'Startup', 'rejected.hr@example.com',
       CONCAT('RedSea Media produces digital campaigns and video content for ',
              'regional brands. Our creative team collaborates with agencies ',
              'on social storytelling and design.'),
       'rejected'
FROM users WHERE email = 'rejected.hr@example.com'
ON DUPLICATE KEY UPDATE
    organization_name = 'RedSea Media',
    website = 'https://redseamedia.example.com',
    industry = 'Media & Entertainment',
    organization_size = '11-50',
    location = 'Giza, Egypt',
    city = 'Giza',
    country = 'Egypt',
    organization_type = 'Startup',
    contact_email = 'rejected.hr@example.com',
    description = CONCAT('RedSea Media produces digital campaigns and video content for ',
                         'regional brands. Our creative team collaborates with agencies ',
                         'on social storytelling and design.'),
    verification_status = 'rejected';

-- ---------- Opportunities across all lifecycle states ----------
INSERT INTO opportunities
    (employer_profile_id, title, description, type, location, remote_status,
     eligibility, required_skills, application_instructions, deadline, status, published_at)
SELECT ep.employer_profile_id,
       'Software Engineering Intern',
       CONCAT('Join a product team and ship features used by university students. ',
              'You will pair with senior engineers, review code, write Python and ',
              'SQL, and own a small project end to end.'),
       'internship', 'Cairo, Egypt', 'on_site',
       '4th-year / final-year students',
       'Python, SQL, Git, Communication',
       'Apply through the ICP portal with your CV and a short note about a project you built.',
       DATE_ADD(CURDATE(), INTERVAL 45 DAY), 'published', NOW()
FROM employer_profiles ep
JOIN users u ON u.user_id = ep.user_id
WHERE u.email = 'hr@brightworks.com'
  AND NOT EXISTS (
      SELECT 1 FROM opportunities o
      WHERE o.employer_profile_id = ep.employer_profile_id
        AND o.title = 'Software Engineering Intern'
  );

INSERT INTO opportunities
    (employer_profile_id, title, description, type, location, remote_status,
     eligibility, required_skills, application_instructions, deadline, status, published_at)
SELECT ep.employer_profile_id,
       'Data Analyst Intern',
       CONCAT('Work with our analytics team to clean datasets, build dashboards, ',
              'and answer product questions with data. You will present findings ',
              'to the team and learn how we measure student outcomes.'),
       'internship', NULL, 'remote',
       'Open to all students',
       'SQL, Excel, Python, Data Analysis',
       'Send your CV through the ICP portal and include a link to a dashboard or analysis you made.',
       DATE_ADD(CURDATE(), INTERVAL 30 DAY), 'published', NOW()
FROM employer_profiles ep
JOIN users u ON u.user_id = ep.user_id
WHERE u.email = 'hr@brightworks.com'
  AND NOT EXISTS (
      SELECT 1 FROM opportunities o
      WHERE o.employer_profile_id = ep.employer_profile_id
        AND o.title = 'Data Analyst Intern'
  );

INSERT INTO opportunities
    (employer_profile_id, title, description, type, location, remote_status,
     eligibility, required_skills, application_instructions, deadline, status, published_at)
SELECT ep.employer_profile_id,
       'Product Design Trainee',
       CONCAT('Learn product design by working on real briefs with our design and ',
              'engineering teams. You will sketch, prototype, and test with students, ',
              'then present what you learned to the team.'),
       'training', 'Cairo, Egypt', 'hybrid',
       '3rd-year students',
       'Figma, UI/UX Design, Communication',
       'Apply through the ICP portal with a portfolio (coursework is fine) and a one-paragraph intro.',
       DATE_ADD(CURDATE(), INTERVAL 60 DAY), 'published', NOW()
FROM employer_profiles ep
JOIN users u ON u.user_id = ep.user_id
WHERE u.email = 'hr@brightworks.com'
  AND NOT EXISTS (
      SELECT 1 FROM opportunities o
      WHERE o.employer_profile_id = ep.employer_profile_id
        AND o.title = 'Product Design Trainee'
  );

INSERT INTO opportunities
    (employer_profile_id, title, description, type, location, remote_status,
     eligibility, required_skills, application_instructions, deadline, status, published_at)
SELECT ep.employer_profile_id,
       'Part-Time QA Associate',
       CONCAT('Help our engineering team write test plans, verify releases across ',
              'desktop and mobile browsers, and report clear reproduction steps ',
              'for student-facing web workflows.'),
       'part_time', 'Alexandria, Egypt', 'hybrid',
       'Final-year students and fresh graduates',
       'Python, Git, Problem Solving',
       'Submit your CV and briefly describe a bug you investigated in a project.',
       DATE_ADD(CURDATE(), INTERVAL 25 DAY), 'published', NOW()
FROM employer_profiles ep
JOIN users u ON u.user_id = ep.user_id
WHERE u.email = 'hr@brightworks.com'
  AND NOT EXISTS (
      SELECT 1 FROM opportunities o
      WHERE o.employer_profile_id = ep.employer_profile_id
        AND o.title = 'Part-Time QA Associate'
  );

-- Published listing whose deadline has already passed (tests FR-12 deadline closure)
INSERT INTO opportunities
    (employer_profile_id, title, description, type, location, remote_status,
     eligibility, required_skills, application_instructions, deadline, status, published_at)
SELECT ep.employer_profile_id,
       'Junior Cloud Engineer',
       CONCAT('Assist our infrastructure engineers with Linux servers, CI pipelines, ',
              'and monitoring dashboards for our campus learning products across ',
              'multiple customer environments.'),
       'full_time', 'Cairo, Egypt', 'on_site',
       'Fresh graduates (0-1 year)',
       'Linux, Docker, Git, Networking',
       'Apply with your CV and summary of cloud coursework.',
       DATE_SUB(CURDATE(), INTERVAL 5 DAY), 'published', DATE_SUB(NOW(), INTERVAL 30 DAY)
FROM employer_profiles ep
JOIN users u ON u.user_id = ep.user_id
WHERE u.email = 'hr@brightworks.com'
  AND NOT EXISTS (
      SELECT 1 FROM opportunities o
      WHERE o.employer_profile_id = ep.employer_profile_id
        AND o.title = 'Junior Cloud Engineer'
  );

-- Closed listing (FR-12)
INSERT INTO opportunities
    (employer_profile_id, title, description, type, location, remote_status,
     eligibility, required_skills, application_instructions, deadline, status, published_at)
SELECT ep.employer_profile_id,
       'Frontend Engineering Intern',
       CONCAT('Build accessible interfaces with HTML, CSS, and JavaScript alongside ',
              'our product designers and engineers. You will work on responsive ',
              'components and review pull requests.'),
       'internship', NULL, 'remote',
       '3rd-year students',
       'HTML, CSS, JavaScript, React',
       'Apply through the ICP portal with your CV and GitHub link.',
       DATE_ADD(CURDATE(), INTERVAL 15 DAY), 'closed', DATE_SUB(NOW(), INTERVAL 14 DAY)
FROM employer_profiles ep
JOIN users u ON u.user_id = ep.user_id
WHERE u.email = 'hr@brightworks.com'
  AND NOT EXISTS (
      SELECT 1 FROM opportunities o
      WHERE o.employer_profile_id = ep.employer_profile_id
        AND o.title = 'Frontend Engineering Intern'
  );

-- Archived listing (FR-13)
INSERT INTO opportunities
    (employer_profile_id, title, description, type, location, remote_status,
     eligibility, required_skills, application_instructions, deadline, status, published_at)
SELECT ep.employer_profile_id,
       'Summer Operations Trainee',
       CONCAT('Support student onboarding events, coordinate mentor schedules, and ',
              'document workflow improvements with our Brightworks operations team ',
              'during the summer term.'),
       'training', 'Cairo, Egypt', 'on_site',
       'Open to all students',
       'Communication, Teamwork, Time Management',
       'Apply with your CV and availability for the summer term.',
       DATE_SUB(CURDATE(), INTERVAL 20 DAY), 'archived', DATE_SUB(NOW(), INTERVAL 45 DAY)
FROM employer_profiles ep
JOIN users u ON u.user_id = ep.user_id
WHERE u.email = 'hr@brightworks.com'
  AND NOT EXISTS (
      SELECT 1 FROM opportunities o
      WHERE o.employer_profile_id = ep.employer_profile_id
        AND o.title = 'Summer Operations Trainee'
  );

-- Hidden listing (FR-28 moderation outcome)
INSERT INTO opportunities
    (employer_profile_id, title, description, type, location, remote_status,
     eligibility, required_skills, application_instructions, deadline, status, published_at)
SELECT ep.employer_profile_id,
       'Urgent Remote Data Entry',
       CONCAT('Complete daily spreadsheet tasks remotely with flexible hours and ',
              'submit weekly summaries to our logistics operations coordinator ',
              'after completing initial onboarding checks.'),
       'other', NULL, 'remote',
       'Open to all students',
       'Excel, Communication',
       'Send your CV and contact details for immediate onboarding.',
       DATE_ADD(CURDATE(), INTERVAL 20 DAY), 'hidden', DATE_SUB(NOW(), INTERVAL 5 DAY)
FROM employer_profiles ep
JOIN users u ON u.user_id = ep.user_id
WHERE u.email = 'suspended.hr@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM opportunities o
      WHERE o.employer_profile_id = ep.employer_profile_id
        AND o.title = 'Urgent Remote Data Entry'
  );

-- Draft listings (FR-09, FR-11)
INSERT INTO opportunities (employer_profile_id, title, status)
SELECT ep.employer_profile_id, 'Marketing Intern', 'draft'
FROM employer_profiles ep
JOIN users u ON u.user_id = ep.user_id
WHERE u.email = 'hr@brightworks.com'
  AND NOT EXISTS (
      SELECT 1 FROM opportunities o
      WHERE o.employer_profile_id = ep.employer_profile_id
        AND o.title = 'Marketing Intern'
  );

INSERT INTO opportunities
    (employer_profile_id, title, description, type, location, remote_status,
     eligibility, required_skills, application_instructions, deadline, status)
SELECT ep.employer_profile_id,
       'Cloud Support Intern',
       CONCAT('Help logistics customers troubleshoot our cloud platform and document ',
              'fixes. You will work with senior engineers, learn our support process, ',
              'and write clear updates for customers.'),
       'internship', 'Cairo, Egypt', 'hybrid',
       'Final-year students and fresh graduates',
       'Networking, SQL, Communication',
       'Apply through the ICP portal with your CV and a short support scenario you handled.',
       DATE_ADD(CURDATE(), INTERVAL 40 DAY), 'draft'
FROM employer_profiles ep
JOIN users u ON u.user_id = ep.user_id
WHERE u.email = 'jobs@niletech.com'
  AND NOT EXISTS (
      SELECT 1 FROM opportunities o
      WHERE o.employer_profile_id = ep.employer_profile_id
        AND o.title = 'Cloud Support Intern'
  );

-- ---------- CVs (Maya left without a CV so fresh upload flow can be demonstrated) ----------
INSERT INTO cvs (student_profile_id, file_name, file_type, file_size_bytes, storage_reference, is_active)
SELECT sp.student_profile_id, 'omar_khaled_cv.pdf', 'pdf', 245760, 'cv/omar_demo.pdf', TRUE
FROM student_profiles sp
JOIN users u ON u.user_id = sp.user_id
WHERE u.email = 'omar@university.edu'
  AND NOT EXISTS (
      SELECT 1 FROM cvs c WHERE c.student_profile_id = sp.student_profile_id
  );

INSERT INTO cvs (student_profile_id, file_name, file_type, file_size_bytes, storage_reference, is_active)
SELECT sp.student_profile_id, 'sara_ali_cv.pdf', 'pdf', 198400, 'cv/sara_demo.pdf', TRUE
FROM student_profiles sp
JOIN users u ON u.user_id = sp.user_id
WHERE u.email = 'sara@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM cvs c WHERE c.student_profile_id = sp.student_profile_id
  );

-- ---------- Applications across all statuses + history ----------
INSERT INTO applications (student_profile_id, opportunity_id, cv_id, cover_message, current_status)
SELECT sp.student_profile_id, o.opportunity_id,
       (SELECT c.cv_id FROM cvs c WHERE c.student_profile_id = sp.student_profile_id AND c.is_active = TRUE LIMIT 1),
       'I completed a data analytics course project using SQL and Python and would love to contribute.',
       'under_review'
FROM student_profiles sp
JOIN users u ON u.user_id = sp.user_id
JOIN opportunities o ON o.title = 'Data Analyst Intern'
WHERE u.email = 'omar@university.edu'
  AND NOT EXISTS (
      SELECT 1 FROM applications a
      WHERE a.student_profile_id = sp.student_profile_id AND a.opportunity_id = o.opportunity_id
  );

INSERT INTO applications (student_profile_id, opportunity_id, cv_id, cover_message, current_status)
SELECT sp.student_profile_id, o.opportunity_id,
       (SELECT c.cv_id FROM cvs c WHERE c.student_profile_id = sp.student_profile_id AND c.is_active = TRUE LIMIT 1),
       'I built responsive React pages for my web engineering project and would enjoy joining your team.',
       'shortlisted'
FROM student_profiles sp
JOIN users u ON u.user_id = sp.user_id
JOIN opportunities o ON o.title = 'Frontend Engineering Intern'
WHERE u.email = 'omar@university.edu'
  AND NOT EXISTS (
      SELECT 1 FROM applications a
      WHERE a.student_profile_id = sp.student_profile_id AND a.opportunity_id = o.opportunity_id
  );

INSERT INTO applications (student_profile_id, opportunity_id, cv_id, cover_message, current_status)
SELECT sp.student_profile_id, o.opportunity_id,
       (SELECT c.cv_id FROM cvs c WHERE c.student_profile_id = sp.student_profile_id AND c.is_active = TRUE LIMIT 1),
       'Interested in applying my Python and Git skills to real product engineering sprints.',
       'submitted'
FROM student_profiles sp
JOIN users u ON u.user_id = sp.user_id
JOIN opportunities o ON o.title = 'Software Engineering Intern'
WHERE u.email = 'sara@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM applications a
      WHERE a.student_profile_id = sp.student_profile_id AND a.opportunity_id = o.opportunity_id
  );

INSERT INTO applications (student_profile_id, opportunity_id, cv_id, cover_message, current_status)
SELECT sp.student_profile_id, o.opportunity_id,
       (SELECT c.cv_id FROM cvs c WHERE c.student_profile_id = sp.student_profile_id AND c.is_active = TRUE LIMIT 1),
       'Organized student workshops and team timelines during sophomore year.',
       'accepted'
FROM student_profiles sp
JOIN users u ON u.user_id = sp.user_id
JOIN opportunities o ON o.title = 'Summer Operations Trainee'
WHERE u.email = 'sara@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM applications a
      WHERE a.student_profile_id = sp.student_profile_id AND a.opportunity_id = o.opportunity_id
  );

INSERT INTO applications (student_profile_id, opportunity_id, cv_id, cover_message, current_status)
SELECT sp.student_profile_id, o.opportunity_id,
       (SELECT c.cv_id FROM cvs c WHERE c.student_profile_id = sp.student_profile_id AND c.is_active = TRUE LIMIT 1),
       'Sharing my class Figma prototypes and usability notes.',
       'rejected'
FROM student_profiles sp
JOIN users u ON u.user_id = sp.user_id
JOIN opportunities o ON o.title = 'Product Design Trainee'
WHERE u.email = 'sara@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM applications a
      WHERE a.student_profile_id = sp.student_profile_id AND a.opportunity_id = o.opportunity_id
  );

-- Application status history
INSERT INTO application_status_history (application_id, changed_by, old_status, new_status, change_note)
SELECT a.application_id, stu_u.user_id, '', 'submitted', 'Application submitted'
FROM applications a
JOIN student_profiles sp ON sp.student_profile_id = a.student_profile_id
JOIN users stu_u ON stu_u.user_id = sp.user_id
WHERE NOT EXISTS (
    SELECT 1 FROM application_status_history h
    WHERE h.application_id = a.application_id AND h.new_status = 'submitted'
);

INSERT INTO application_status_history (application_id, changed_by, old_status, new_status, change_note)
SELECT a.application_id, emp_u.user_id, 'submitted', 'under_review', 'Application moved to initial screening.'
FROM applications a
JOIN opportunities o ON o.opportunity_id = a.opportunity_id
JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id
JOIN users emp_u ON emp_u.user_id = ep.user_id
WHERE a.current_status IN ('under_review', 'shortlisted', 'accepted', 'rejected')
  AND NOT EXISTS (
      SELECT 1 FROM application_status_history h
      WHERE h.application_id = a.application_id AND h.new_status = 'under_review'
  );

INSERT INTO application_status_history (application_id, changed_by, old_status, new_status, change_note)
SELECT a.application_id, emp_u.user_id, 'under_review', 'shortlisted', 'Shortlisted for technical interview.'
FROM applications a
JOIN opportunities o ON o.opportunity_id = a.opportunity_id
JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id
JOIN users emp_u ON emp_u.user_id = ep.user_id
WHERE a.current_status IN ('shortlisted', 'accepted')
  AND NOT EXISTS (
      SELECT 1 FROM application_status_history h
      WHERE h.application_id = a.application_id AND h.new_status = 'shortlisted'
  );

INSERT INTO application_status_history (application_id, changed_by, old_status, new_status, change_note)
SELECT a.application_id, emp_u.user_id, 'shortlisted', 'accepted', 'Offer extended to candidate.'
FROM applications a
JOIN opportunities o ON o.opportunity_id = a.opportunity_id
JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id
JOIN users emp_u ON emp_u.user_id = ep.user_id
WHERE a.current_status = 'accepted'
  AND NOT EXISTS (
      SELECT 1 FROM application_status_history h
      WHERE h.application_id = a.application_id AND h.new_status = 'accepted'
  );

INSERT INTO application_status_history (application_id, changed_by, old_status, new_status, change_note)
SELECT a.application_id, emp_u.user_id, 'under_review', 'rejected', 'Portfolio requirements did not match the role.'
FROM applications a
JOIN opportunities o ON o.opportunity_id = a.opportunity_id
JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id
JOIN users emp_u ON emp_u.user_id = ep.user_id
WHERE a.current_status = 'rejected'
  AND NOT EXISTS (
      SELECT 1 FROM application_status_history h
      WHERE h.application_id = a.application_id AND h.new_status = 'rejected'
  );

-- ---------- Interviews ----------
INSERT INTO interviews (application_id, scheduled_at, mode, meeting_details, status)
SELECT a.application_id,
       DATE_ADD(NOW(), INTERVAL 7 DAY),
       'online',
       'Video call link will be shared via Brightworks calendar invite.',
       'scheduled'
FROM applications a
JOIN opportunities o ON o.opportunity_id = a.opportunity_id
WHERE o.title = 'Frontend Engineering Intern'
  AND a.current_status = 'shortlisted'
  AND NOT EXISTS (
      SELECT 1 FROM interviews i WHERE i.application_id = a.application_id
  );

-- ---------- Saved Opportunities ----------
INSERT IGNORE INTO saved_opportunities (student_profile_id, opportunity_id)
SELECT sp.student_profile_id, o.opportunity_id
FROM student_profiles sp
JOIN users u ON u.user_id = sp.user_id
JOIN opportunities o ON o.title IN ('Software Engineering Intern', 'Data Analyst Intern')
WHERE u.email = 'maya@university.edu';

-- ---------- Notifications (read and unread) ----------
INSERT INTO notifications (user_id, message, notification_type, read_at)
SELECT u.user_id,
       'Your organization Brightworks was approved. You can now publish opportunities.',
       'employer_approved',
       NOW()
FROM users u
WHERE u.email = 'hr@brightworks.com'
  AND NOT EXISTS (
      SELECT 1 FROM notifications n
      WHERE n.user_id = u.user_id AND n.notification_type = 'employer_approved'
  );

INSERT INTO notifications (user_id, message, notification_type, read_at)
SELECT u.user_id,
       'Your organization RedSea Media was not approved. You can update your profile, but publishing stays locked.',
       'employer_rejected',
       NULL
FROM users u
WHERE u.email = 'rejected.hr@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM notifications n
      WHERE n.user_id = u.user_id AND n.notification_type = 'employer_rejected'
  );

INSERT INTO notifications (user_id, message, notification_type, read_at)
SELECT u.user_id,
       'Your listing \'Urgent Remote Data Entry\' was hidden by an administrator after a report.',
       'listing_hidden',
       NULL
FROM users u
WHERE u.email = 'suspended.hr@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM notifications n
      WHERE n.user_id = u.user_id AND n.notification_type = 'listing_hidden'
  );

INSERT INTO notifications (user_id, message, notification_type, read_at)
SELECT u.user_id,
       'Your application for Frontend Engineering Intern was shortlisted.',
       'application_status',
       NULL
FROM users u
WHERE u.email = 'omar@university.edu'
  AND NOT EXISTS (
      SELECT 1 FROM notifications n
      WHERE n.user_id = u.user_id AND n.notification_type = 'application_status'
  );

INSERT INTO notifications (user_id, message, notification_type, read_at)
SELECT u.user_id,
       'An online interview was scheduled for your Frontend Engineering Intern application.',
       'interview_scheduled',
       NOW()
FROM users u
WHERE u.email = 'omar@university.edu'
  AND NOT EXISTS (
      SELECT 1 FROM notifications n
      WHERE n.user_id = u.user_id AND n.notification_type = 'interview_scheduled'
  );

-- ---------- Reports (open x2, dismissed x1, actioned x1) ----------
INSERT INTO reports (reporter_user_id, opportunity_id, reason, description, status)
SELECT u.user_id, o.opportunity_id, 'misleading_information',
       'The listing title says Part-Time QA Associate, but the schedule expects full-time hours.',
       'open'
FROM users u
JOIN opportunities o ON o.title = 'Part-Time QA Associate'
WHERE u.email = 'sara@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM reports r
      WHERE r.reporter_user_id = u.user_id AND r.opportunity_id = o.opportunity_id AND r.status = 'open'
  );

INSERT INTO reports (reporter_user_id, opportunity_id, reason, description, status)
SELECT u.user_id, o.opportunity_id, 'other',
       'Please verify that the required skills match the listed eligibility criteria.',
       'open'
FROM users u
JOIN opportunities o ON o.title = 'Software Engineering Intern'
WHERE u.email = 'omar@university.edu'
  AND NOT EXISTS (
      SELECT 1 FROM reports r
      WHERE r.reporter_user_id = u.user_id AND r.opportunity_id = o.opportunity_id AND r.status = 'open'
  );

INSERT INTO reports (reporter_user_id, opportunity_id, reason, description, status, resolved_at)
SELECT u.user_id, o.opportunity_id, 'inappropriate_content',
       'Wanted to confirm whether the remote analytics link is from a verified employer.',
       'dismissed', DATE_SUB(NOW(), INTERVAL 2 DAY)
FROM users u
JOIN opportunities o ON o.title = 'Data Analyst Intern'
WHERE u.email = 'sara@example.com'
  AND NOT EXISTS (
      SELECT 1 FROM reports r
      WHERE r.reporter_user_id = u.user_id AND r.opportunity_id = o.opportunity_id AND r.status = 'dismissed'
  );

INSERT INTO reports (reporter_user_id, opportunity_id, reason, description, status, resolved_at)
SELECT u.user_id, o.opportunity_id, 'suspicious_scam',
       'Listing requested personal banking details before completing an interview.',
       'actioned', DATE_SUB(NOW(), INTERVAL 1 DAY)
FROM users u
JOIN opportunities o ON o.title = 'Urgent Remote Data Entry'
WHERE u.email = 'omar@university.edu'
  AND NOT EXISTS (
      SELECT 1 FROM reports r
      WHERE r.reporter_user_id = u.user_id AND r.opportunity_id = o.opportunity_id AND r.status = 'actioned'
  );

-- ---------- Moderation Actions (audit trail for approvals, suspensions, dismiss, hide) ----------
INSERT INTO moderation_actions (admin_id, target_user_id, action_type, action_note)
SELECT adm.user_id, emp_u.user_id, 'approve_employer', 'Verified organization website and registration.'
FROM users adm
JOIN users emp_u ON emp_u.email = 'hr@brightworks.com'
WHERE adm.email = 'admin@icp.edu'
  AND NOT EXISTS (
      SELECT 1 FROM moderation_actions ma
      WHERE ma.target_user_id = emp_u.user_id AND ma.action_type = 'approve_employer'
  );

INSERT INTO moderation_actions (admin_id, target_user_id, action_type, action_note)
SELECT adm.user_id, emp_u.user_id, 'reject_employer', 'Incomplete organization verification details.'
FROM users adm
JOIN users emp_u ON emp_u.email = 'rejected.hr@example.com'
WHERE adm.email = 'admin@icp.edu'
  AND NOT EXISTS (
      SELECT 1 FROM moderation_actions ma
      WHERE ma.target_user_id = emp_u.user_id AND ma.action_type = 'reject_employer'
  );

INSERT INTO moderation_actions (admin_id, target_user_id, action_type, action_note)
SELECT adm.user_id, stu_u.user_id, 'suspend', 'Account suspended for policy violation.'
FROM users adm
JOIN users stu_u ON stu_u.email = 'laila@university.edu'
WHERE adm.email = 'admin@icp.edu'
  AND NOT EXISTS (
      SELECT 1 FROM moderation_actions ma
      WHERE ma.target_user_id = stu_u.user_id AND ma.action_type = 'suspend'
  );

INSERT INTO moderation_actions (admin_id, target_user_id, action_type, action_note)
SELECT adm.user_id, emp_u.user_id, 'suspend', 'Suspended after suspicious listing report.'
FROM users adm
JOIN users emp_u ON emp_u.email = 'suspended.hr@example.com'
WHERE adm.email = 'admin@icp.edu'
  AND NOT EXISTS (
      SELECT 1 FROM moderation_actions ma
      WHERE ma.target_user_id = emp_u.user_id AND ma.action_type = 'suspend'
  );

INSERT INTO moderation_actions (admin_id, report_id, opportunity_id, action_type, action_note)
SELECT adm.user_id, r.report_id, r.opportunity_id, 'dismiss_report', 'Verified employer identity and listing details.'
FROM users adm
JOIN reports r ON r.status = 'dismissed'
JOIN opportunities o ON o.opportunity_id = r.opportunity_id AND o.title = 'Data Analyst Intern'
WHERE adm.email = 'admin@icp.edu'
  AND NOT EXISTS (
      SELECT 1 FROM moderation_actions ma
      WHERE ma.report_id = r.report_id AND ma.action_type = 'dismiss_report'
  );

INSERT INTO moderation_actions (admin_id, report_id, opportunity_id, action_type, action_note)
SELECT adm.user_id, r.report_id, r.opportunity_id, 'hide_listing', 'Listing asked for sensitive financial details.'
FROM users adm
JOIN reports r ON r.status = 'actioned'
JOIN opportunities o ON o.opportunity_id = r.opportunity_id AND o.title = 'Urgent Remote Data Entry'
WHERE adm.email = 'admin@icp.edu'
  AND NOT EXISTS (
      SELECT 1 FROM moderation_actions ma
      WHERE ma.report_id = r.report_id AND ma.action_type = 'hide_listing'
  );

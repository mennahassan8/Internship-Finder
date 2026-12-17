-- FR-07 and FR-11 demo data. Run AFTER seed.sql, because it looks users up by
-- email. One approved employer (can publish) and one pending employer (tests the
-- FR-11 "unapproved employer" alternative), plus three published listings and
-- one title-only draft. Safe to run more than once.
-- Round 2: city/country/organization_type are stored alongside the unchanged
-- human-readable location text; industries and eligibility use the fixed lists.
USE icp_db;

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
FROM users
WHERE email = 'hr@brightworks.com'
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
FROM users
WHERE email = 'jobs@niletech.com'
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

-- ---------- Three published listings (future deadlines) ----------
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

-- ---------- One title-only draft (FR-09) ----------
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

-- ---------- One complete draft for the Pending employer (FR-11 denial) ----------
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

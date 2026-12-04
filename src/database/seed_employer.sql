-- FR-07 and FR-11 demo data. Run AFTER seed.sql, because it looks users up by
-- email. One approved employer (can publish) and one pending employer (tests the
-- FR-11 "unapproved employer" alternative), plus three published listings and
-- one title-only draft. Safe to run more than once.
USE icp_db;

INSERT INTO employer_profiles
    (user_id, organization_name, website, industry, organization_size,
     location, contact_email, description, verification_status)
SELECT user_id, 'Brightworks', 'https://brightworks.example.com', 'Technology',
       '51-200', 'Cairo, Egypt', 'hr@brightworks.com',
       'Brightworks is a product studio building learning tools for universities. '
       'Interns own real features, work with senior engineers, and join a hybrid team.',
       'approved'
FROM users
WHERE email = 'hr@brightworks.com'
ON DUPLICATE KEY UPDATE
    organization_name = 'Brightworks',
    website = 'https://brightworks.example.com',
    industry = 'Technology',
    organization_size = '51-200',
    location = 'Cairo, Egypt',
    contact_email = 'hr@brightworks.com',
    description = 'Brightworks is a product studio building learning tools for universities. '
                  'Interns own real features, work with senior engineers, and join a hybrid team.',
    verification_status = 'approved';

INSERT INTO employer_profiles
    (user_id, organization_name, website, industry, organization_size,
     location, contact_email, description, verification_status)
SELECT user_id, 'NileTech', 'https://niletech.example.com', 'Software',
       '11-50', 'Cairo, Egypt', 'jobs@niletech.com',
       'NileTech builds cloud platforms for logistics companies across North Africa. '
       'Our teams work from Cairo and remotely.',
       'pending'
FROM users
WHERE email = 'jobs@niletech.com'
ON DUPLICATE KEY UPDATE
    organization_name = 'NileTech',
    website = 'https://niletech.example.com',
    industry = 'Software',
    organization_size = '11-50',
    location = 'Cairo, Egypt',
    contact_email = 'jobs@niletech.com',
    description = 'NileTech builds cloud platforms for logistics companies across North Africa. '
                  'Our teams work from Cairo and remotely.',
    verification_status = 'pending';

-- ---------- Three published listings (future deadlines) ----------
INSERT INTO opportunities
    (employer_profile_id, title, description, type, location, remote_status,
     eligibility, required_skills, application_instructions, deadline, status, published_at)
SELECT ep.employer_profile_id,
       'Software Engineering Intern',
       'Join a product team and ship features used by university students. '
       'You will pair with senior engineers, review code, and own a small project end to end.',
       'internship', 'Cairo, Egypt', 'on_site',
       '3rd- or 4th-year Computer Science students with a portfolio or course project.',
       'Python, SQL, Git, clear communication',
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
       'Work with our analytics team to clean datasets, build dashboards, and answer '
       'product questions with data.',
       'internship', NULL, 'remote',
       'Students in any year who have completed a statistics or data course.',
       'SQL, Excel, Python or R, attention to detail',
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
       'Learn product design by working on real briefs with our design and engineering teams. '
       'You will sketch, prototype, and test with students.',
       'training', 'Cairo, Egypt', 'hybrid',
       'Students graduating in 2027 or 2028 with an interest in UX or product design.',
       'Figma, wireframing, user research basics',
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
       'Help logistics customers troubleshoot our cloud platform and document fixes.',
       'internship', 'Cairo, Egypt', 'hybrid',
       'Students in their final two years of a Computing or Information Systems degree.',
       'Networking basics, SQL, clear written English',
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

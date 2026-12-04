-- FR-07 demo profiles. Run AFTER seed.sql, because it looks users up by email.
-- One approved employer (can publish) and one pending employer (tests the
-- FR-11 "unapproved employer" alternative). Safe to run more than once.
USE icp_db;

INSERT INTO employer_profiles
    (user_id, organization_name, website, industry, organization_size,
     location, contact_email, description, verification_status)
SELECT user_id, 'Brightworks', 'https://brightworks.example.com', 'Technology',
       '51–200', 'Cairo, Egypt', 'hr@brightworks.com',
       'Brightworks is a product studio building learning tools for universities. '
       'Interns own real features, work with senior engineers, and join a hybrid team.',
       'approved'
FROM users
WHERE email = 'hr@brightworks.com'
ON DUPLICATE KEY UPDATE
    organization_name = 'Brightworks',
    website = 'https://brightworks.example.com',
    industry = 'Technology',
    organization_size = '51–200',
    location = 'Cairo, Egypt',
    contact_email = 'hr@brightworks.com',
    description = 'Brightworks is a product studio building learning tools for universities. '
                  'Interns own real features, work with senior engineers, and join a hybrid team.',
    verification_status = 'approved';

INSERT INTO employer_profiles
    (user_id, organization_name, website, industry, organization_size,
     location, contact_email, description, verification_status)
SELECT user_id, 'NileTech', 'https://niletech.example.com', 'Software',
       '11–50', 'Cairo, Egypt', 'jobs@niletech.com',
       'NileTech builds cloud platforms for logistics companies across North Africa. '
       'Our teams work from Cairo and remotely.',
       'pending'
FROM users
WHERE email = 'jobs@niletech.com'
ON DUPLICATE KEY UPDATE
    organization_name = 'NileTech',
    website = 'https://niletech.example.com',
    industry = 'Software',
    organization_size = '11–50',
    location = 'Cairo, Egypt',
    contact_email = 'jobs@niletech.com',
    description = 'NileTech builds cloud platforms for logistics companies across North Africa. '
                  'Our teams work from Cairo and remotely.',
    verification_status = 'pending';

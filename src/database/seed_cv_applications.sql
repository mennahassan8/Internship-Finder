-- FR-19 and FR-20 demo data. Run AFTER seed.sql and seed_employer.sql.
-- Seeds a sample application and status timeline for omar@university.edu so
-- application history can be inspected immediately, while maya@university.edu
-- remains free to demonstrate fresh CV upload and application submission.
-- Safe to run more than once.
USE icp_db;

INSERT INTO applications (student_profile_id, opportunity_id, cv_id, cover_message, current_status)
SELECT sp.student_profile_id,
       o.opportunity_id,
       NULL,
       'I completed a data analytics course project using SQL and Python and would love to contribute.',
       'under_review'
FROM student_profiles sp
JOIN users u ON u.user_id = sp.user_id
JOIN opportunities o ON o.title = 'Data Analyst Intern' AND o.status = 'published'
WHERE u.email = 'omar@university.edu'
  AND NOT EXISTS (
      SELECT 1 FROM applications a
      WHERE a.student_profile_id = sp.student_profile_id
        AND a.opportunity_id = o.opportunity_id
  );

INSERT INTO application_status_history (application_id, changed_by, old_status, new_status, change_note)
SELECT a.application_id,
       u.user_id,
       '',
       'submitted',
       'Application submitted'
FROM applications a
JOIN student_profiles sp ON sp.student_profile_id = a.student_profile_id
JOIN users u ON u.user_id = sp.user_id
WHERE u.email = 'omar@university.edu'
  AND NOT EXISTS (
      SELECT 1 FROM application_status_history h
      WHERE h.application_id = a.application_id
        AND h.new_status = 'submitted'
  );

INSERT INTO application_status_history (application_id, changed_by, old_status, new_status, change_note)
SELECT a.application_id,
       emp_u.user_id,
       'submitted',
       'under_review',
       'Application moved to initial screening.'
FROM applications a
JOIN student_profiles sp ON sp.student_profile_id = a.student_profile_id
JOIN users stu_u ON stu_u.user_id = sp.user_id
JOIN opportunities o ON o.opportunity_id = a.opportunity_id
JOIN employer_profiles ep ON ep.employer_profile_id = o.employer_profile_id
JOIN users emp_u ON emp_u.user_id = ep.user_id
WHERE stu_u.email = 'omar@university.edu'
  AND a.current_status = 'under_review'
  AND NOT EXISTS (
      SELECT 1 FROM application_status_history h
      WHERE h.application_id = a.application_id
        AND h.new_status = 'under_review'
  );

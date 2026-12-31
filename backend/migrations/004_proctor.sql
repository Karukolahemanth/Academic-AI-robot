-- Optional MySQL 8 extension. Run after the core schema exists.
-- Existing subject rows retain NULL until a verified result is imported.
SET @add_external = IF(
  EXISTS(SELECT 1 FROM information_schema.columns
         WHERE table_schema = DATABASE() AND table_name = 'students_academic_scores'
           AND column_name = 'external_marks'),
  'SELECT 1',
  'ALTER TABLE students_academic_scores ADD COLUMN external_marks DECIMAL(8,2) NULL CHECK (external_marks >= 0)'
);
PREPARE add_external_column FROM @add_external;
EXECUTE add_external_column;
DEALLOCATE PREPARE add_external_column;

CREATE TABLE IF NOT EXISTS student_proctor_observations (
    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    proctor_id INT NOT NULL,
    observation TEXT NOT NULL,
    created_at DATETIME NOT NULL,
    INDEX observation_owner (proctor_id, student_id, created_at),
    FOREIGN KEY (student_id) REFERENCES students_core(student_id),
    FOREIGN KEY (proctor_id) REFERENCES users(user_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

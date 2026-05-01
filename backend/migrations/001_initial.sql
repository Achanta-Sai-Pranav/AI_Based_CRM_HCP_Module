CREATE TABLE IF NOT EXISTS hcp_interactions (
  id INT AUTO_INCREMENT PRIMARY KEY,
  session_id VARCHAR(100) NOT NULL,
  hcp_name VARCHAR(255) NULL,
  interaction_type VARCHAR(100) NULL,
  interaction_date VARCHAR(20) NULL,
  interaction_time VARCHAR(20) NULL,
  topics_discussed TEXT NULL,
  sentiment VARCHAR(20) NULL,
  outcomes TEXT NULL,
  follow_up_email_draft TEXT NULL,
  conversation_summary TEXT NULL,
  raw_input_json JSON NOT NULL,
  extracted_entities_json JSON NOT NULL,
  confidence_json JSON NOT NULL,
  completeness_json JSON NOT NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  INDEX idx_hcp_interactions_session_id (session_id)
);

CREATE TABLE IF NOT EXISTS interaction_attendees (
  id INT AUTO_INCREMENT PRIMARY KEY,
  interaction_id INT NOT NULL,
  name VARCHAR(255) NOT NULL,
  role VARCHAR(255) NULL,
  INDEX idx_attendees_interaction_id (interaction_id),
  CONSTRAINT fk_attendees_interaction
    FOREIGN KEY (interaction_id) REFERENCES hcp_interactions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS interaction_materials (
  id INT AUTO_INCREMENT PRIMARY KEY,
  interaction_id INT NOT NULL,
  title VARCHAR(255) NOT NULL,
  material_type VARCHAR(100) NULL,
  product_ref VARCHAR(100) NULL,
  details TEXT NULL,
  INDEX idx_materials_interaction_id (interaction_id),
  CONSTRAINT fk_materials_interaction
    FOREIGN KEY (interaction_id) REFERENCES hcp_interactions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS interaction_samples (
  id INT AUTO_INCREMENT PRIMARY KEY,
  interaction_id INT NOT NULL,
  product_name VARCHAR(255) NOT NULL,
  sample_identifier VARCHAR(100) NULL,
  quantity INT NULL,
  unit VARCHAR(50) NULL,
  notes TEXT NULL,
  INDEX idx_samples_interaction_id (interaction_id),
  CONSTRAINT fk_samples_interaction
    FOREIGN KEY (interaction_id) REFERENCES hcp_interactions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS interaction_followups (
  id INT AUTO_INCREMENT PRIMARY KEY,
  interaction_id INT NOT NULL,
  action_text TEXT NOT NULL,
  status VARCHAR(50) NOT NULL DEFAULT 'pending',
  due_date VARCHAR(20) NULL,
  priority VARCHAR(50) NULL,
  INDEX idx_followups_interaction_id (interaction_id),
  CONSTRAINT fk_followups_interaction
    FOREIGN KEY (interaction_id) REFERENCES hcp_interactions(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS conversation_messages (
  id INT AUTO_INCREMENT PRIMARY KEY,
  session_id VARCHAR(100) NOT NULL,
  role VARCHAR(20) NOT NULL,
  content TEXT NOT NULL,
  tool_name VARCHAR(100) NULL,
  created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_conversation_messages_session_id (session_id)
);

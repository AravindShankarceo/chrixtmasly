-- PostgreSQL schema (reference). The app applies migrations itself from app/db.py on start.

CREATE TABLE schema_version (
	version SERIAL NOT NULL, 
	PRIMARY KEY (version)
);

CREATE TABLE analytics (
	id SERIAL NOT NULL, 
	greeting_id VARCHAR(16), 
	event_type VARCHAR(20) NOT NULL, 
	country_code VARCHAR(2), 
	referrer_category VARCHAR(16), 
	visitor_hash VARCHAR(32), 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_analytics_type_time ON analytics (event_type, created_at);

CREATE TABLE audit_log (
	id SERIAL NOT NULL, 
	action VARCHAR(40) NOT NULL, 
	detail VARCHAR(300) NOT NULL, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE settings (
	key VARCHAR(40) NOT NULL, 
	value TEXT NOT NULL, 
	PRIMARY KEY (key)
);

CREATE TABLE themes (
	id VARCHAR(32) NOT NULL, 
	name VARCHAR(80) NOT NULL, 
	description VARCHAR(200) NOT NULL, 
	preview_image VARCHAR(200) NOT NULL, 
	configuration_json TEXT NOT NULL, 
	is_active BOOLEAN NOT NULL, 
	position INTEGER NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE greetings (
	id VARCHAR(16) NOT NULL, 
	sender_name VARCHAR(40) NOT NULL, 
	recipient_name VARCHAR(40) NOT NULL, 
	message VARCHAR(280) NOT NULL, 
	theme_id VARCHAR(32) NOT NULL, 
	customisation_json TEXT NOT NULL, 
	manage_hash VARCHAR(64) NOT NULL, 
	created_at INTEGER NOT NULL, 
	expires_at INTEGER, 
	status VARCHAR(10) NOT NULL, 
	PRIMARY KEY (id), 
	CHECK (status in ('active','deleted')), 
	FOREIGN KEY(theme_id) REFERENCES themes (id)
);

CREATE INDEX ix_greetings_created ON greetings (created_at);

CREATE TABLE reports (
	id SERIAL NOT NULL, 
	greeting_id VARCHAR(16) NOT NULL, 
	reason VARCHAR(500) NOT NULL, 
	status VARCHAR(10) NOT NULL, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(greeting_id) REFERENCES greetings (id)
);

CREATE INDEX ix_reports_greeting_id ON reports (greeting_id);

CREATE TABLE shortlinks (
	id SERIAL NOT NULL, 
	greeting_id VARCHAR(16) NOT NULL, 
	provider VARCHAR(32) NOT NULL, 
	original_url VARCHAR(300) NOT NULL, 
	short_url VARCHAR(300), 
	provider_status VARCHAR(120) NOT NULL, 
	created_at INTEGER NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(greeting_id) REFERENCES greetings (id)
);

CREATE INDEX ix_shortlinks_greeting_id ON shortlinks (greeting_id);

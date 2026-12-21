-- PostgreSQL baseline for an empty database only. Already installed on production.
BEGIN;
CREATE TABLE "user" (
	id SERIAL NOT NULL,
	email VARCHAR(120) NOT NULL,
	password_hash VARCHAR(255),
	google_id VARCHAR(255),
	role VARCHAR(20),
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id),
	UNIQUE (email)
);
CREATE TABLE password_reset_otp (
	id SERIAL NOT NULL,
	email VARCHAR(120) NOT NULL,
	otp_hash VARCHAR(255) NOT NULL,
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	attempts INTEGER,
	used BOOLEAN,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	verified_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id)
);
CREATE INDEX ix_password_reset_otp_email ON password_reset_otp (email);
CREATE TABLE link (
	id SERIAL NOT NULL,
	slug VARCHAR(64),
	short VARCHAR(64),
	long TEXT NOT NULL,
	owner_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	clicks INTEGER,
	last_clicked TIMESTAMP WITHOUT TIME ZONE,
	expires_at TIMESTAMP WITH TIME ZONE,
	vanity BOOLEAN,
	PRIMARY KEY (id),
	FOREIGN KEY(owner_id) REFERENCES "user" (id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX ix_link_slug ON link (slug);
CREATE INDEX ix_link_long ON link (long);
CREATE UNIQUE INDEX ix_link_short ON link (short);
CREATE TABLE click_event (
	id SERIAL NOT NULL,
	link_id INTEGER NOT NULL,
	user_id INTEGER,
	ip_address VARCHAR(45),
	user_agent TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id),
	FOREIGN KEY(link_id) REFERENCES link (id) ON DELETE CASCADE,
	FOREIGN KEY(user_id) REFERENCES "user" (id) ON DELETE SET NULL
);

COMMIT;

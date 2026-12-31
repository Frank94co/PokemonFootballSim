-- Frozen Python schema for synthetic import regression tests. No user data.
-- Optional management tables not exercised by these fixtures can be absent.

CREATE TABLE countries (
	id INTEGER NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	code VARCHAR(3) NOT NULL, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (name), 
	UNIQUE (code)
);

CREATE TABLE competitions (
	id INTEGER NOT NULL, 
	country_id INTEGER NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	short_name VARCHAR(50), 
	type VARCHAR(9) NOT NULL, 
	division INTEGER, 
	gender VARCHAR(1) NOT NULL, 
	is_active BOOLEAN, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_competition_country_name UNIQUE (country_id, name), 
	CONSTRAINT ck_division_positive CHECK (division >= 1), 
	FOREIGN KEY(country_id) REFERENCES countries (id)
);

CREATE TABLE seasons (
	id INTEGER NOT NULL, 
	competition_id INTEGER NOT NULL, 
	name VARCHAR(20) NOT NULL, 
	start_date DATETIME, 
	end_date DATETIME, 
	is_finished BOOLEAN, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_season_competition_name UNIQUE (competition_id, name), 
	FOREIGN KEY(competition_id) REFERENCES competitions (id)
);

CREATE TABLE clubs (
	id INTEGER NOT NULL, 
	country_id INTEGER NOT NULL, 
	catalog_key VARCHAR(30), 
	name VARCHAR(150) NOT NULL, 
	city VARCHAR(100), 
	founded INTEGER, 
	is_active BOOLEAN NOT NULL, 
	predecessor_club_id INTEGER, 
	last_division INTEGER, 
	status_note VARCHAR(250), 
	PRIMARY KEY (id), 
	FOREIGN KEY(country_id) REFERENCES countries (id), 
	UNIQUE (catalog_key), 
	FOREIGN KEY(predecessor_club_id) REFERENCES clubs (id)
);

CREATE TABLE teams (
	id INTEGER NOT NULL, 
	country_id INTEGER NOT NULL, 
	name VARCHAR(150) NOT NULL, 
	short_name VARCHAR(50), 
	city VARCHAR(100), 
	stadium VARCHAR(150), 
	founded INTEGER, 
	club_id INTEGER, 
	parent_team_id INTEGER, 
	catalog_key VARCHAR(30), 
	territory VARCHAR(100), 
	size VARCHAR(1), 
	attack FLOAT, 
	defense FLOAT, 
	morale FLOAT, 
	gender VARCHAR(1) NOT NULL, 
	is_active BOOLEAN, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(country_id) REFERENCES countries (id), 
	FOREIGN KEY(club_id) REFERENCES clubs (id), 
	FOREIGN KEY(parent_team_id) REFERENCES teams (id), 
	UNIQUE (catalog_key)
);

CREATE TABLE team_seasons (
	id INTEGER NOT NULL, 
	team_id INTEGER NOT NULL, 
	season_id INTEGER NOT NULL, 
	group_number INTEGER, 
	side VARCHAR(1), 
	is_promoted BOOLEAN, 
	is_relegated BOOLEAN, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_team_season UNIQUE (team_id, season_id), 
	FOREIGN KEY(team_id) REFERENCES teams (id), 
	FOREIGN KEY(season_id) REFERENCES seasons (id)
);

CREATE TABLE standings (
	id INTEGER NOT NULL, 
	season_id INTEGER NOT NULL, 
	team_id INTEGER NOT NULL, 
	position INTEGER, 
	played INTEGER, 
	won INTEGER, 
	drawn INTEGER, 
	lost INTEGER, 
	goals_for INTEGER, 
	goals_against INTEGER, 
	goal_diff INTEGER, 
	points INTEGER, 
	form VARCHAR(10), 
	updated_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_standing_season_team UNIQUE (season_id, team_id), 
	FOREIGN KEY(season_id) REFERENCES seasons (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id)
);

CREATE TABLE team_finances (
	team_id INTEGER NOT NULL, 
	balance INTEGER NOT NULL, 
	PRIMARY KEY (team_id), 
	FOREIGN KEY(team_id) REFERENCES teams (id)
);

CREATE TABLE players (
	id INTEGER NOT NULL, 
	team_id INTEGER, 
	first_name VARCHAR(100) NOT NULL, 
	last_name VARCHAR(100) NOT NULL, 
	position VARCHAR(30), 
	dorsal INTEGER, 
	is_titular BOOLEAN, 
	nationality VARCHAR(100), 
	birth_date DATETIME, 
	overall FLOAT, 
	pace FLOAT, 
	shooting FLOAT, 
	passing FLOAT, 
	defending FLOAT, 
	stamina FLOAT, 
	is_active BOOLEAN, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id)
);

CREATE TABLE player_contracts (
	id INTEGER NOT NULL, 
	player_id INTEGER NOT NULL, 
	team_id INTEGER NOT NULL, 
	start_year INTEGER NOT NULL, 
	end_year INTEGER NOT NULL, 
	annual_wage INTEGER NOT NULL, 
	status VARCHAR(24) NOT NULL, 
	ended_year INTEGER, 
	PRIMARY KEY (id), 
	CHECK (end_year > start_year), 
	CHECK (annual_wage >= 0), 
	FOREIGN KEY(player_id) REFERENCES players (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id)
);

CREATE TABLE matches (
	id INTEGER NOT NULL, 
	season_id INTEGER NOT NULL, 
	home_team_id INTEGER NOT NULL, 
	away_team_id INTEGER NOT NULL, 
	matchday INTEGER, 
	round VARCHAR(13), 
	status VARCHAR(11), 
	scheduled_at DATETIME, 
	played_at DATETIME, 
	home_score INTEGER, 
	away_score INTEGER, 
	is_second_leg BOOLEAN, 
	first_leg_match_id INTEGER, 
	notes TEXT, 
	lineup_payload TEXT, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_different_teams CHECK (home_team_id != away_team_id), 
	FOREIGN KEY(season_id) REFERENCES seasons (id), 
	FOREIGN KEY(home_team_id) REFERENCES teams (id), 
	FOREIGN KEY(away_team_id) REFERENCES teams (id), 
	FOREIGN KEY(first_leg_match_id) REFERENCES matches (id)
);

CREATE TABLE match_events (
	id INTEGER NOT NULL, 
	match_id INTEGER NOT NULL, 
	player_id INTEGER, 
	player_out_id INTEGER, 
	team_id INTEGER NOT NULL, 
	type VARCHAR(12) NOT NULL, 
	minute INTEGER, 
	extra_time BOOLEAN, 
	notes VARCHAR(255), 
	PRIMARY KEY (id), 
	FOREIGN KEY(match_id) REFERENCES matches (id), 
	FOREIGN KEY(player_id) REFERENCES players (id), 
	FOREIGN KEY(player_out_id) REFERENCES players (id), 
	FOREIGN KEY(team_id) REFERENCES teams (id)
);

CREATE TABLE fifp_editions (
	id INTEGER NOT NULL, 
	kind VARCHAR(20) NOT NULL, 
	gender VARCHAR(1) NOT NULL, 
	year INTEGER NOT NULL, 
	payload TEXT NOT NULL, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_fifp_edition UNIQUE (kind, gender, year)
);

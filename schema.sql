-- =====================================================================
-- DSCI 551 Course Project - FARS fatal crash database (MySQL 8, InnoDB)
-- Alexis Meints & Jasmine Ng
--
-- Core entities (from the Phase I ER diagram):
--     crash 1 --- N vehicle 1 --- N person
--     crash 1 --- N person   (non-occupants such as pedestrians have no vehicle)
-- Code columns reference small lookup tables (code -> label) so labels are
-- stored once instead of being repeated in every row (3NF).
--
-- BASELINE PHYSICAL DESIGN: only primary keys, unique keys and the indexes
-- InnoDB REQUIRES for foreign keys (a child FK column must be the leftmost
-- column of some index). They are named explicitly (idx_...) so the
-- experiments can refer to them. Notice that several of them are on
-- low-selectivity columns (weather has ~15 distinct values) - they exist for
-- integrity, not speed. Every extra secondary index (ix_...) is added and
-- compared in 05_experiments.py.
-- =====================================================================

drop database if exists fars;
create database fars character set utf8mb4;
use fars;

-- ---------------- lookup tables ----------------
create table state (
    state_code   tinyint unsigned primary key,
    state_name   varchar(100) not null
);

create table county (
    state_code   tinyint unsigned not null,
    county_code  smallint unsigned not null,
    county_name  varchar(100) not null,
    primary key (state_code, county_code),
    foreign key (state_code) references state(state_code)
);

create table weather (
    weather_code tinyint unsigned primary key,
    weather_name varchar(100) not null
);

create table light_condition (
    light_code   tinyint unsigned primary key,
    light_name   varchar(100) not null
);

create table make (
    make_code    smallint unsigned primary key,
    make_name    varchar(100) not null
);

-- model codes are only unique within a make
create table make_model (
    make_code    smallint unsigned not null,
    model_code   smallint unsigned not null,
    model_name   varchar(100) not null,
    primary key (make_code, model_code),
    foreign key (make_code) references make(make_code)
);

create table body_type (
    body_type_code tinyint unsigned primary key,
    body_type_name varchar(100) not null
);

create table person_type (
    person_type_code tinyint unsigned primary key,
    person_type_name varchar(100) not null
);

create table injury_severity (
    injury_severity_code tinyint unsigned primary key,
    injury_severity_name varchar(100) not null
);

create table restraint_use (
    restraint_use_code tinyint unsigned primary key,
    restraint_use_name varchar(100) not null
);

-- ---------------- crash ----------------
-- crash_id is a surrogate key assigned in (crash_year, st_case) order, so the
-- clustered index (InnoDB stores rows in PK order) keeps each year together.
-- (crash_year, st_case) is the natural key from FARS -> UNIQUE.
create table crash (
    crash_id       int unsigned primary key,
    st_case        int unsigned not null,
    crash_year     smallint unsigned not null,
    state_code     tinyint unsigned not null,
    county_code    smallint unsigned not null,
    crash_date     date not null,
    crash_hour     tinyint unsigned,                 -- NULL = unknown
    crash_minute   tinyint unsigned,
    day_of_week    tinyint unsigned,                 -- 1 = Sunday ... 7 = Saturday
    latitude       decimal(9,6),
    longitude      decimal(10,6),
    weather_code   tinyint unsigned,
    light_code     tinyint unsigned,
    num_vehicles   smallint unsigned,
    num_persons    smallint unsigned,
    fatality_count tinyint unsigned not null,
    unique key uk_crash_natural (crash_year, st_case),
    key idx_crash_county  (state_code, county_code),  -- FK index
    key idx_crash_weather (weather_code),             -- FK index
    key idx_crash_light   (light_code),               -- FK index
    foreign key (state_code, county_code) references county(state_code, county_code),
    foreign key (weather_code) references weather(weather_code),
    foreign key (light_code)   references light_condition(light_code),
    check (crash_year between 1975 and 2100),
    check (crash_hour is null or crash_hour <= 23),
    check (day_of_week is null or day_of_week between 1 and 7),
    check (fatality_count >= 1)                      -- FARS = fatal crashes only
);

-- ---------------- vehicle ----------------
-- uk_vehicle_natural starts with crash_id, so InnoDB also uses it as the
-- index behind the crash_id foreign key (no separate FK index needed).
create table vehicle (
    vehicle_id     int unsigned primary key,
    crash_id       int unsigned not null,
    vehicle_no     tinyint unsigned not null,
    make_code      smallint unsigned,
    model_code     smallint unsigned,
    model_year     smallint unsigned,                -- NULL = unknown
    body_type_code tinyint unsigned,
    is_speeding    boolean,                          -- NULL = unknown
    is_hit_and_run boolean,
    num_occupants  smallint unsigned,
    deaths         tinyint unsigned,
    unique key uk_vehicle_natural (crash_id, vehicle_no),
    key idx_vehicle_make_model (make_code, model_code),  -- FK index
    key idx_vehicle_body (body_type_code),               -- FK index
    foreign key (crash_id) references crash(crash_id),
    foreign key (make_code, model_code) references make_model(make_code, model_code),
    foreign key (body_type_code) references body_type(body_type_code)
);

-- ---------------- person ----------------
-- vehicle_id is NULL for non-occupants (vehicle_no = 0).
create table person (
    person_id            int unsigned primary key,
    crash_id             int unsigned not null,
    vehicle_id           int unsigned,
    vehicle_no           tinyint unsigned not null,
    person_no            tinyint unsigned not null,
    person_type_code     tinyint unsigned,
    age                  tinyint unsigned,           -- NULL = unknown
    sex                  char(1),                    -- 'M' / 'F' / NULL = unknown
    injury_severity_code tinyint unsigned,
    restraint_use_code   tinyint unsigned,
    seating_position     tinyint unsigned,
    unique key uk_person_natural (crash_id, vehicle_no, person_no),
    key idx_person_vehicle (vehicle_id),                   -- FK index
    key idx_person_type (person_type_code),                -- FK index
    key idx_person_injury (injury_severity_code),          -- FK index
    key idx_person_restraint (restraint_use_code),         -- FK index
    foreign key (crash_id)   references crash(crash_id),
    foreign key (vehicle_id) references vehicle(vehicle_id),
    foreign key (person_type_code)     references person_type(person_type_code),
    foreign key (injury_severity_code) references injury_severity(injury_severity_code),
    foreign key (restraint_use_code)   references restraint_use(restraint_use_code),
    check (sex in ('M', 'F')),
    check (age is null or age <= 120),
    check (vehicle_no > 0 or vehicle_id is null)     -- non-occupants have no vehicle
);

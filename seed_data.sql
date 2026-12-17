
BEGIN;

-- Auditors
INSERT INTO "Auditors" ("AuditorID", "AuditorName" , "isActive" )
VALUES
    ('AUD1111', 'Marry Sera' , FALSE ),
    ('AUD2222', 'John Doe' , TRUE),
    ('AUD3333', 'Kim Yonpil', TRUE ),
    ('AUD4444', 'Eren Yeager', TRUE),
    ('AUD5555', 'Cat Maew' ,TRUE)
ON CONFLICT ("AuditorID") DO NOTHING;

-- Engagements (Clients)

INSERT INTO "Engagements" ("EngagementID", "EngagementName" ,"isActive", "ManagerID" )
VALUES
    ('ENG001', 'AAA Example Co,. Ltd', TRUE, 'AUD4444'),
    ('ENG002', 'BBB Example Co,. Ltd' ,FALSE, 'AUD5555'),
    ('ENG003', 'CCC Example Co,. Ltd' ,TRUE, 'AUD5555'),
    ('ENG004', 'DDD Example Co,. Ltd' ,TRUE, 'AUD4444'),
    ('ENG005', 'EEE Example Co,. Ltd' ,TRUE, 'AUD5555'),
    ('ENG006', 'FFF Example Co,. Ltd' ,TRUE, 'AUD5555')
ON CONFLICT ("EngagementID") DO NOTHING;


-- Auditor assignments
INSERT INTO "AuditorEngagements" ("AuditorID", "EngagementID")
VALUES
    ('AUD1111', 'ENG001'), --AAA
    ('AUD1111', 'ENG002'), --BBB
    ('AUD2222', 'ENG003'),
    ('AUD2222', 'ENG004'),
    ('AUD2222', 'ENG006'),
    ('AUD3333', 'ENG001'),
    ('AUD3333', 'ENG005'),
    ('AUD3333', 'ENG003'), --CCC
    ('AUD3333', 'ENG002'),
    ('AUD4444', 'ENG001'),
    ('AUD4444', 'ENG004'), --DDD
    ('AUD5555', 'ENG003'),
    ('AUD5555', 'ENG002'), --BBB
    ('AUD5555', 'ENG006'), --FFF
    ('AUD5555', 'ENG005')  --EEE

ON CONFLICT ("AuditorID", "EngagementID") DO NOTHING;

COMMIT;

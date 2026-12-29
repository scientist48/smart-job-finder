from job_collection.normalization import normalize,dedupe
from job_collection.service import queries,matches
def test_normalize():
    x=normalize({"title":"Analyst","company":"A","location":"Remote","url":"https://x.test/1"},"demo")
    assert x["remote"] is True and x["job_id"].startswith("demo:")
def test_dedupe():assert len(dedupe([{"url":"https://x/1"},{"url":"https://x/1/"}]))==1
def test_queries():assert queries({"job_titles":["Data Analyst"]},{"keywords":["BI"]})==["Data Analyst","BI"]
def test_filters():
    j={"remote":True,"country":"UK","location":"Remote","title":"Analyst","description":"","employment_type":"Full-time"}
    assert matches(j,{"remote_preference":"remote","countries":["UK"]})
    assert not matches(j,{"remote_preference":"onsite"})



def test_map_jobicy_job():
    from job_collection.providers.public import map_jobicy_job
    row = map_jobicy_job({
        "id": 123, "jobTitle": "Data Analyst", "companyName": "Example Co",
        "jobGeo": "Anywhere", "jobDescription": "Analyze data",
        "url": "https://jobicy.com/jobs/123", "pubDate": "2026-12-20T10:00:00Z",
        "jobType": ["Full-Time"], "jobIndustry": ["Data Science & Analytics"],
        "salaryMin": 50000, "salaryMax": 70000,
        "salaryCurrency": "USD", "salaryPeriod": "yearly"
    })
    assert row["title"] == "Data Analyst"
    assert row["company"] == "Example Co"
    assert row["remote"] is True
    assert row["url"].startswith("https://jobicy.com/")
    assert row["salary"] == "50000-70000 USD yearly"


def test_map_usajobs_item():
    from job_collection.providers.other import map_usajobs_item
    row = map_usajobs_item({"MatchedObjectDescriptor": {
        "PositionTitle": "Data Analyst", "OrganizationName": "Example Agency",
        "PositionLocationDisplay": "Washington, DC",
        "PositionURI": "https://www.usajobs.gov/job/123",
        "PositionSummary": "Analyze reports", "PublicationStartDate": "2026-12-20",
        "PositionSchedule": [{"Name": "Full-time"}],
        "PositionRemuneration": [{"MinimumRange": "60000", "MaximumRange": "80000", "RateIntervalCode": "Per Year"}]
    }})
    assert row["title"] == "Data Analyst"
    assert row["company"] == "Example Agency"
    assert row["country"] == "United States"
    assert row["url"].endswith("/123")
    assert row["employment_type"] == "Full-time"
    assert row["salary"] == "60000-80000 Per Year"


from ai.matching_engine import recommend_opportunities


volunteer = {
    "id": 1,
    "skills": "Python, Teaching, Communication",
    "interests": "Education, Children",
    "location": "Bengaluru",
    "availability": "Weekends"
}

opportunities = [
    {
        "id": 101,
        "title": "Teaching Assistant",
        "description": "Teach children basic computer skills",
        "required_skills": "Teaching, Communication, Python",
        "location": "Bengaluru",
        "availability": "Weekends"
    },
    {
        "id": 102,
        "title": "Python Developer",
        "description": "Develop a website for an NGO",
        "required_skills": "Python, Web Development",
        "location": "Bengaluru",
        "availability": "Weekdays"
    },
    {
        "id": 103,
        "title": "Marketing Volunteer",
        "description": "Help with event promotions",
        "required_skills": "Marketing, Event Management",
        "location": "Mysuru",
        "availability": "Weekdays"
    }
]


results = recommend_opportunities(
    volunteer,
    opportunities,
    top_n=3
)

print("\nVOLENTRA AI MATCHING RESULTS")
print("=" * 45)

for result in results:
    print(f"\nRank: {result['rank']}")
    print(f"Opportunity: {result['title']}")
    print(f"Match: {result['match_percentage']}%")
    print(f"Explanation: {result['explanation']}")

assert len(results) == 3
assert results[0]["title"] == "Teaching Assistant"
assert results[0]["match_score"] >= results[1]["match_score"]
assert results[1]["match_score"] >= results[2]["match_score"]
assert results[0]["rank"] == 1

print("\nAll three synthetic examples passed!")

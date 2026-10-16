import random
from datetime import date, timedelta

from app.db import get_conn

rng = random.Random(42)
TODAY = date.today()

FIRST = ["Anh", "Bình", "Châu", "Dũng", "Giang", "Hà", "Khôi", "Lan", "Minh", "Nam",
         "Phương", "Quân", "Thảo", "Trang", "Vy"]
LAST = ["Nguyễn", "Trần", "Lê", "Phạm", "Hoàng", "Vũ", "Đặng", "Bùi"]
CITIES = ["Hồ Chí Minh", "Hà Nội", "Đà Nẵng"]
COMPANIES = ["Lotus Data", "Saigon Pixel", "Mekong Labs", "Red River Soft",
             "Hoi An Cloud", "Pho Analytics", "Banyan Systems", "Lantern AI"]
DOMAINS = ["fintech", "thương mại điện tử", "logistics", "y tế", "giáo dục"]
AVAILABILITY = ["immediately", "2_weeks", "1_month", "not_looking"]
ROLES = {
    "AI Engineer": ["Python", "PyTorch", "LLM", "LangChain", "Vector Search", "AWS", "Docker"],
    "Data Engineer": ["Python", "SQL", "Airflow", "Spark", "AWS", "Redshift"],
    "Backend Developer": ["Java", "Go", "Microservices", "PostgreSQL", "Docker", "Kafka"],
    "Frontend Developer": ["TypeScript", "React", "CSS", "Testing"],
    "DevOps Engineer": ["AWS", "Terraform", "Docker", "Kubernetes", "CI/CD"],
}


def months_ago(n):
    return TODAY - timedelta(days=30 * n)


def exp(company, title, start, end, skills, desc=None):
    return dict(company=company, title=title, start_date=start, end_date=end,
                skills=skills, description=desc or f"{title} tại {company}")


def make_history(role, n_jobs):
    pool, items, prev_start = ROLES[role], [], TODAY
    for i in range(n_jobs):
        if i == 0:
            end = None if rng.random() < 0.6 else TODAY - timedelta(days=rng.randint(30, 200))
        else:
            end = prev_start - timedelta(days=rng.randint(0, 60))
        start = (end or TODAY) - timedelta(days=rng.randint(10, 40) * 30)
        prev_start = start
        level = rng.choice(["", "", "Senior "])
        items.append(exp(rng.choice(COMPANIES), f"{level}{role}", start, end,
                         rng.sample(pool, k=min(len(pool), rng.randint(2, 4)))))
    return items


def special_candidates():
    return [
        dict(full_name="Nguyễn Minh Anh", headline="Senior AI Engineer", city="Hồ Chí Minh",
             availability="2_weeks", summary="Hồ sơ sạch, khoảng 6 năm kinh nghiệm AI/ML.",
             exps=[exp("Mekong Labs", "AI Engineer", months_ago(72), months_ago(30), ["Python", "PyTorch"]),
                   exp("Lantern AI", "Senior AI Engineer", months_ago(30), None,
                       ["Python", "LLM", "Vector Search", "AWS"])]),
        dict(full_name="Trần Quốc Bảo", headline="Backend Developer", city="Hà Nội",
             availability="immediately", summary="Thay đổi công việc thường xuyên.",
             exps=[exp(c, "Backend Developer", months_ago(s), months_ago(e) if e else None, ["Java", "PostgreSQL"])
                   for c, s, e in [("Saigon Pixel", 40, 32), ("Red River Soft", 32, 24),
                                   ("Banyan Systems", 24, 16), ("Pho Analytics", 16, 8),
                                   ("Hoi An Cloud", 8, None)]]),
        dict(full_name="Lê Thu Hà", headline="Data Engineer", city="Đà Nẵng",
             availability="1_month", summary="Có khoảng nghỉ dài giữa hai công việc.",
             exps=[exp("Pho Analytics", "Data Engineer", months_ago(60), months_ago(40), ["Python", "SQL", "Airflow"]),
                   exp("Lotus Data", "Data Engineer", months_ago(26), None, ["Python", "SQL", "AWS"])]),
        dict(full_name="Phạm Gia Huy", headline=None, city=None, availability="unknown",
             summary=None, exps=[]),
        dict(full_name="Hoàng Mai Linh", headline="DevOps Engineer", city="Hồ Chí Minh",
             availability="2_weeks", summary="Vừa làm toàn thời gian vừa nhận dự án freelance.",
             exps=[exp("Hoi An Cloud", "DevOps Engineer", months_ago(48), None, ["AWS", "Terraform", "Docker"]),
                   exp("Freelance", "DevOps Consultant", months_ago(30), months_ago(10), ["Kubernetes", "CI/CD"])]),
        dict(full_name="Vũ Đức Khải", headline="Senior AI Engineer", city="Hồ Chí Minh",
             availability="immediately", summary="Chức danh Senior nhưng thời gian làm việc ngắn.",
             exps=[exp("Banyan Systems", "Senior AI Engineer", months_ago(18), None, ["Python", "LLM"])]),
    ]


def random_candidates(n):
    out = []
    for _ in range(n):
        role = rng.choice(list(ROLES))
        out.append(dict(
            full_name=f"{rng.choice(LAST)} {rng.choice(FIRST)} {rng.choice(FIRST)}",
            headline=role, city=rng.choice(CITIES),
            availability=rng.choice(AVAILABILITY),
            summary=f"Làm việc trong lĩnh vực {rng.choice(DOMAINS)}.",
            exps=make_history(role, rng.randint(1, 4)),
        ))
    return out


def main():
    people = special_candidates() + random_candidates(34)
    with get_conn() as conn:
        conn.execute("TRUNCATE candidates CASCADE")
        for p in people:
            cid = conn.execute(
                "INSERT INTO candidates (full_name, headline, location_city, availability, summary) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id",
                (p["full_name"], p["headline"], p["city"], p["availability"], p["summary"]),
            ).fetchone()["id"]
            with conn.cursor() as cur:
                cur.executemany(
                    "INSERT INTO experiences (candidate_id, company, title, start_date, end_date, description, skills) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                    [(cid, e["company"], e["title"], e["start_date"], e["end_date"],
                      e["description"], e["skills"]) for e in p["exps"]],
                )
    print(f"Đã nạp {len(people)} ứng viên tổng hợp.")


if __name__ == "__main__":
    main()
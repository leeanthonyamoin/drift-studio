"""Owner API round trips: each screen's data reads, saves, and refuses bad input readably."""

from app.chat.handoff import save_rental_inquiry
from app.chat.service import new_conversation
from app.models import Booking, Lead
from tests.conftest import NOW

API = "/api/v1/owner"
CLASS = {"capacity": 20, "style": "HIP HOP (BEGINNER)", "class_date": "2026-12-23", "start_time": "7:00 PM", "price_php": 350}


def a_class(owner, *names, **over):
    """A class form with these coaches picked, adding their profiles."""
    known = {c["name"]: c["id"] for c in owner.get(f"{API}/coaches").json()}
    for n in names:
        if n not in known:
            known[n] = owner.post(f"{API}/coaches", json={"name": n}).json()["id"]
    return {**CLASS, "coach_ids": [known[n] for n in names], **over}


def test_summary_counts(owner):
    data = owner.get(f"{API}/summary").json()
    assert set(data) == {"new_leads", "upcoming_bookings", "class_bookings", "upcoming_classes", "unanswered_faqs"}


# --- Classes -----------------------------------------------------------------


def test_add_edit_and_remove_a_class(owner):
    form = a_class(owner, "MAVI", "KAI")
    res = owner.post(f"{API}/classes", json=form)
    assert res.status_code == 201, res.text
    added = res.json()
    assert added["coaches"] == ["MAVI", "KAI"] and added["added_by_owner"] is True
    assert added["starts_at"] == "2026-12-23T19:00:00"

    edited = owner.put(f"{API}/classes/{added['id']}", json={**form, "price_php": "400", "capacity": "15"}).json()
    assert edited["price_php"] == 400 and edited["capacity"] == 15 and edited["booked"] == 0
    assert any(c["id"] == added["id"] for c in owner.get(f"{API}/classes").json())

    assert owner.delete(f"{API}/classes/{added['id']}").status_code == 204
    assert all(c["id"] != added["id"] for c in owner.get(f"{API}/classes").json())


def test_bad_class_input_is_a_readable_422(owner):
    res = owner.post(f"{API}/classes", json=a_class(owner, "MAVI", class_date="next tuesday"))
    assert res.status_code == 422 and res.json()["detail"] == "Date must be a date like 2027-01-16."


def test_unknown_fields_are_refused(owner):
    assert owner.post(f"{API}/classes", json=a_class(owner, "MAVI", is_admin=True)).status_code == 422


# --- Bookings ----------------------------------------------------------------


def booking(**over):
    return {"space_id": "hall-a", "booking_date": "2026-12-26", "start_time": "14:00", "end_time": "17:00", "booked_for": "Crew A", **over}


def test_add_list_and_remove_a_booking(owner):
    created = owner.post(f"{API}/bookings", json=booking())
    assert created.status_code == 201, created.text
    data = owner.get(f"{API}/bookings").json()
    assert [b["booked_for"] for b in data["bookings"]] == ["Crew A"]
    assert "hall-a" in {s["id"] for s in data["spaces"]}
    assert owner.delete(f"{API}/bookings/{created.json()['id']}").status_code == 204


def test_overlapping_booking_is_refused(owner):
    owner.post(f"{API}/bookings", json=booking())
    res = owner.post(f"{API}/bookings", json=booking(start_time="16:00", end_time="18:00", booked_for="Crew B"))
    assert res.status_code == 422 and "already booked" in res.json()["detail"]


def test_book_a_rental_request(owner, db):
    conv = new_conversation(db)
    args = {"date": "2026-12-28", "start_time": "18:00", "duration_hours": 2, "pax": 10, "purpose": "dance_rehearsal",
            "space_id": "hall-a", "name": "Ana", "contact": "0917 000 0000"}
    lead_id = save_rental_inquiry(db, conv.id, NOW, args)["lead_id"]
    res = owner.post(f"{API}/bookings/from-request/{lead_id}", json={})
    assert res.status_code == 201, res.text
    assert res.json()["start_time"] == "18:00" and res.json()["end_time"] == "20:00"
    db.expire_all()
    assert db.get(Lead, lead_id).status == "booked" and db.query(Booking).count() == 1


# --- Leads and conversations ---------------------------------------------------


def test_leads_status_and_transcript(owner, db):
    conv = new_conversation(db)
    lead = Lead(conversation_id=conv.id, kind="handoff", handoff_reason="complaint", question="Late coach", contact="@ana")
    db.add(lead)
    db.commit()

    data = owner.get(f"{API}/leads").json()
    assert data["statuses"] == ["new", "contacted", "booked", "closed"] and data["leads"][0]["question"] == "Late coach"
    assert owner.patch(f"{API}/leads/{lead.id}", json={"status": "contacted"}).json()["status"] == "contacted"
    assert owner.patch(f"{API}/leads/{lead.id}", json={"status": "lost"}).status_code == 422

    convs = owner.get(f"{API}/conversations").json()
    assert convs[0]["id"] == conv.id and convs[0]["lead_count"] == 1
    detail = owner.get(f"{API}/conversations/{conv.id}").json()
    assert detail["leads"][0]["id"] == lead.id
    assert owner.get(f"{API}/conversations/nope").status_code == 404
    assert owner.delete(f"{API}/conversations/{conv.id}").status_code == 204
    assert owner.get(f"{API}/leads").json()["leads"] == []


# --- Studio details ------------------------------------------------------------


def test_studio_details_and_saving_a_fact(owner):
    data = owner.get(f"{API}/studio").json()
    assert [s["key"] for s in data["sections"]] == ["studio", "location", "contact", "classes"]
    field = next(f for s in data["sections"] for f in s["fields"] if not f["is_json"] and f["text"])
    assert owner.patch(f"{API}/studio/facts", json={"values": {field["key"]: field["text"] + "!"}}).json() == {"changed": 1}
    assert owner.patch(f"{API}/studio/facts", json={"values": {"secret.key": "x"}}).status_code == 422


def test_save_a_room_and_a_venue(owner):
    venue = owner.get(f"{API}/studio").json()["venues"][0]
    room = venue["rooms"][0]
    saved = owner.put(f"{API}/studio/rooms/{room['id']}", json={"name": room["name"], "rates": {room["id"]: 1500}, "capacity_pax": "40"}).json()
    assert saved["rates"][0]["rate_php_per_hour"] == 1500 and saved["capacity_pax"] == 40
    saved = owner.put(f"{API}/studio/venues/{venue['id']}", json={"open_time": "9:00 AM", "close_time": "22:00", "address": ""}).json()
    assert saved["open_time"] == "09:00" and "address" in saved["unknown"]


# --- FAQs and announcements ----------------------------------------------------


def test_faq_round_trip(owner):
    added = owner.post(f"{API}/faqs", json={"question": "Can I bring a speaker?"}).json()
    assert added["verified"] is False
    answered = owner.put(f"{API}/faqs/{added['id']}", json={"question": added["question"], "answer": "Yes, a small one."}).json()
    assert answered["verified"] is True
    assert owner.delete(f"{API}/faqs/{added['id']}").status_code == 204
    assert owner.delete(f"{API}/faqs/{added['id']}").status_code == 422


def test_announcement_round_trip(owner):
    added = owner.post(f"{API}/announcements", json={"message": "New Zumba slot", "starts_on": "2026-12-20"}).json()
    assert added["active"] is True and added["ends_on"] is None
    assert owner.post(f"{API}/announcements", json={"message": "x", "starts_on": "2026-12-20", "ends_on": "2026-12-01"}).status_code == 422
    assert owner.delete(f"{API}/announcements/{added['id']}").status_code == 204


# --- Data health and embed -----------------------------------------------------


def test_data_health_lists_gaps_and_sync_is_off(owner):
    data = owner.get(f"{API}/data-health").json()
    assert data["gaps"] and data["sync_enabled"] is False
    assert owner.post(f"{API}/sync").status_code == 409


def test_embed_snippet_points_at_the_widget_and_this_api(owner):
    snippet = owner.get(f"{API}/embed").json()["snippet"]
    assert snippet == '<script type="module" src="http://localhost:5173/widget/drift-chat.js" data-api="http://testserver"></script>'

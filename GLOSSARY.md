# Drift Studio

The data and API behind Drift Studio, a dance studio that offers classes, workshops, Zumba and studio rental. Its assistant answers from the owner's confirmed Facts and passes everything else to staff.

## Studio offerings

**Class**:
A single paid dance session with a coach, style, date, time and price, listed by the studio.
_Avoid_: Product, variant, workshop

**Camp**:
A multi-week program in which one coach (or a collab pair) teaches the same piece once a week for a fixed series of sessions.
_Avoid_: Course, series, intensive

**Coach**:
A person who teaches a Class or Camp. Each has a profile the owner picks from when adding a Class.
_Avoid_: Instructor, teacher, choreographer

**Collab**:
A Class or Camp taught jointly by two coaches, written "COACH X COACH".
_Avoid_: Duo class, joint class

**Style**:
The dance genre a Class or Camp teaches, e.g. Femme, Open Style, Dancehall.
_Avoid_: Genre, category

**Capacity**:
How many spots a Class has. Spots left is the Capacity minus the spots held by Class Bookings.
_Avoid_: Slots, max pax (that is a Space's capacity)

**Class Booking**:
One or more spots in a Class held for a visitor, made on the site, made by the assistant in the chat once the visitor agrees to the details, or entered by the owner.
_Avoid_: Registration, reservation, Booking (on its own)

## Rentals

**Venue**:
A rentable location with its own hours and policies text. Drift Studio has one.
_Avoid_: Branch, location, studio (on its own)

**Space**:
One rentable room inside a Venue for one kind of use, with its size, hourly rate and approximate capacity. The same room has a Space per use, and renting one takes the whole room.
_Avoid_: Room, hall, studio (on its own)

**Rental**:
Paid use of a Space for a rehearsal, photo shoot or video shoot. Only the studio itself can confirm one; the assistant never does.
_Avoid_: Booking, reservation (for anything the assistant does)

**Event**:
Any use of a Space other than a rehearsal or shoot, such as a party or performance. Drift Studio rents for events, but they always go to staff.
_Avoid_: Party, function

**Booking**:
A confirmed Rental of one Space for a time range on one day, entered by the owner or made from a Rental Inquiry. The assistant may say a time is booked, never by whom, and never that a time is free.
_Avoid_: Reservation, slot

**Announcement**:
A short owner notice with a date range (holiday hours, a new workshop), shown on the home page and given to the assistant while active.
_Avoid_: Banner, news

## Assistant

**Fact**:
A piece of studio information the owner has confirmed and that the assistant may state, always with its source.
_Avoid_: Knowledge, info

**Unverified Fact**:
Information the owner has not confirmed yet. The assistant never states it.
_Avoid_: Guess, assumption, TBD

**Lead**:
A saved record of a visitor the staff should follow up with, holding the visitor's name, contact and question. It is either a Rental Inquiry or a Handoff.
_Avoid_: Ticket, case, contact

**Rental Inquiry**:
A Lead holding a visitor's wanted date, start time, duration, headcount and purpose for a Rental. It never confirms or holds a slot.
_Avoid_: Booking request, reservation

**Handoff**:
A Lead created when the assistant passes a conversation to staff because of a payment problem, complaint, refund, special request, Event, a short-notice Rental, or anything it can't answer from Facts.
_Avoid_: Escalation, transfer

**Conversation**:
One visitor's exchange with the assistant on one channel, made of turns.
_Avoid_: Chat, session, thread

**Channel**:
The place a Conversation happens: the demo web chat now, later Messenger, Instagram or Chatwoot.
_Avoid_: Platform, integration

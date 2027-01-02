"""Story 3: notices from what was recorded."""

from tests.comm_api import Comm, due, turned_on

KID = "Kavya Kumar"


def rule(admin, event, **more):
    url = f"{admin.base}/rules"
    found = next(r for r in admin.get(url)["items"] if r["event"] == event)
    body = {"version": found["version"], "on": True, **more}
    return admin.call("PUT", f"{url}/{event}", body)


def news(family):
    return family.get("/family/circulars")["items"]


def school_mail(mailbox):
    return [m for m in mailbox if m.template == "school_news"]


def marked_absent(world, **rule_options):
    org, admin = turned_on(world)
    family = admin.family(admin.kids[KID])
    teacher = admin.class_teacher()
    rule(admin, "absence", **rule_options)
    return org, admin, family, teacher


def test_one_notice_for_an_absence_and_no_details_outside(world, mailbox):
    _org, _admin, family, teacher = marked_absent(world)
    teacher.mark(Kavya="absent")
    world.work()
    (item,) = news(family)
    assert KID in item["body"] and item["kind"] == "automatic"
    (message,) = school_mail(mailbox)
    assert set(message.values) == {"school"}  # no name, no date
    # Saving the register again, changed and changed back, does not tell twice.
    teacher.mark(Kavya="present")
    teacher.mark(Kavya="absent")
    world.work()
    assert len(news(family)) == 1 and len(school_mail(mailbox)) == 1


def test_nothing_while_the_kind_is_off(world, mailbox):
    _org, admin = turned_on(world)
    family = admin.family(admin.kids[KID])
    admin.class_teacher().mark(Kavya="absent")
    world.work()
    assert news(family) == [] and school_mail(mailbox) == []


def test_a_mark_corrected_before_the_sending_time_sends_nothing(world, mailbox):
    org, _admin, family, teacher = marked_absent(world, send_at="23:59")
    teacher.mark(Kavya="absent")
    world.work()
    teacher.mark(Kavya="present")
    due(org)
    assert news(family) == [] and school_mail(mailbox) == []


def test_the_rules_belong_to_those_who_set_up(world):
    org, admin = turned_on(world)
    Comm(org, org.person("principal", 0)).get(f"{admin.base}/rules", 403)

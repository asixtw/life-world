"""確認首頁只採計帳號當地今天的正式習慣貢獻。"""
from app.schemas import Confirm, DraftCreate, GoalCreate, Profile
from conftest import confirm_payload
from test_goal_journey import advance, payload


def test_today_action_ids_use_owner_timezone_after_confirmation(app):
    service = app.state.service
    me, _, _ = service.guest(None)
    owner = me['owner_id']
    goal = service.create_goal(owner, GoalCreate(**payload()))
    action_id = goal['actions'][0]['id']
    advance(app, '2026-10-27T17:00:00+00:00')
    saved = service.create_draft(owner, DraftCreate(
        raw_text='練習半小時', goal_id=goal['id'], occurred_at='2026-10-27T16:30:00+00:00',
        contributions=[{'action_id': action_id, 'quantity': '0.5'}],
    ))
    assert service.state(owner)['today_done_action_ids'] == []
    service.confirm(owner, saved['id'], Confirm(**confirm_payload(saved)))
    world = service.state(owner)
    assert world['today_done_action_ids'] == [action_id]
    assert world['experiences'][0]['contributions'] == [{'action_id': action_id, 'quantity': '0.5'}]
    other, _, _ = service.guest(None)
    service.create_goal(other['owner_id'], GoalCreate(**payload(dates=['2026-10-28'])))
    assert service.state(other['owner_id'])['today_done_action_ids'] == []
    service.profile(owner, Profile(name='測試者', bio='時區', timezone='America/Los_Angeles'))
    assert service.state(owner)['today_done_action_ids'] == [action_id]
    advance(app, '2026-10-28T07:00:00+00:00')
    assert service.state(owner)['today_done_action_ids'] == []


def test_today_pending_contribution_does_not_mark_habit_done(app):
    service = app.state.service
    me, _, _ = service.guest(None)
    owner = me['owner_id']
    goal = service.create_goal(owner, GoalCreate(**payload()))
    action_id = goal['actions'][0]['id']
    advance(app, '2026-10-29T02:00:00+00:00')
    saved = service.create_draft(owner, DraftCreate(
        raw_text='今天也有練習', goal_id=goal['id'], occurred_at='2026-10-29T01:00:00+00:00',
        contributions=[{'action_id': action_id, 'quantity': '0.5'}],
    ))
    service.confirm(owner, saved['id'], Confirm(**confirm_payload(saved)))
    world = service.state(owner)
    assert world['streak']['today_done'] is True
    assert world['today_done_action_ids'] == []
    assert world['experiences'][0]['contributions'] == []
    pending = world['goals'][0]['pending_contributions'][0]
    assert (pending['action_id'], pending['status']) == (action_id, 'pending')

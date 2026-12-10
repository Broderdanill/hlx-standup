// Native field IDs. Existing record IDs/GUIDs are preserved.
export const N={
  "rev": 536871000,
  "c1": 536871001,
  "c2": 536871002,
  "c3": 536871003,
  "template": 536871004,
  "custom": 536871005,
  "timer": 536871006,
  "limit": 536871007,
  "warning": 536871008,
  "random": 536871009,
  "reorder": 536871010,
  "layout": 536871011,
  "sound": 536871012,
  "inactivePresent": 536871013,
  "login": 536871014,
  "avatar": 536871015,
  "team": 536871016,
  "profile": 536871017,
  "status": 536871018,
  "meeting": 536871019,
  "actor": 536871020,
  "type": 536871021,
  "base": 536871022,
  "meetingName": 536871023,
  "teamName": 536871024,
  "leaderName": 536871025,
  "speakerId": 536871026,
  "text": 536871027,
  "kind": 536871028,
  "speaker": 536871029,
  "quick": 536871030,
  "people": 536871031,
  "previousId": 536871032,
  "previousText": 536871033,
  "done": 536871034,
  "targetId": 536871035,
  "targetActor": 536871036,
  "memberId": 536871037,
  "memberName": 536871038,
  "memberLogin": 536871039,
  "position": 536871040,
  "question": 536871041,
  "textKey": 536871042,
  "textValue": 536871043
} as const;
export type NativeKey=keyof typeof N;
export const nativeFields:Record<string,NativeKey[]>={
  "Team": [
    "rev",
    "c1"
  ],
  "Template": [
    "rev",
    "c1"
  ],
  "Profile": [
    "rev",
    "c1",
    "c2",
    "template",
    "custom",
    "timer",
    "limit",
    "warning",
    "random",
    "reorder",
    "layout",
    "sound",
    "inactivePresent",
    "team"
  ],
  "Event": [
    "rev",
    "c1",
    "c2",
    "c3",
    "meeting",
    "actor",
    "type",
    "base",
    "meetingName",
    "teamName",
    "leaderName",
    "speakerId",
    "text",
    "kind",
    "speaker",
    "quick",
    "people",
    "previousId",
    "previousText",
    "done",
    "targetId",
    "targetActor",
    "memberId",
    "memberName",
    "memberLogin",
    "template",
    "custom",
    "timer",
    "limit",
    "warning",
    "random",
    "reorder",
    "layout",
    "sound",
    "inactivePresent",
    "login",
    "avatar",
    "team",
    "profile",
    "status"
  ],
  "Text": [
    "rev",
    "c1"
  ],
  "User Profile": [
    "rev",
    "login",
    "avatar"
  ],
  "Personal Selection": [
    "rev",
    "team",
    "profile",
    "login"
  ],
  "Membership Request": [
    "rev",
    "login",
    "memberName",
    "status",
    "team"
  ],
  "Team Member": [
    "rev",
    "position",
    "memberId",
    "memberName",
    "memberLogin",
    "team"
  ],
  "Template Question": [
    "rev",
    "position",
    "question",
    "template"
  ],
  "Profile Question": [
    "rev",
    "position",
    "question",
    "profile"
  ],
  "Profile Inactive Member": [
    "rev",
    "position",
    "memberId",
    "profile"
  ],
  "Meeting Participant": [
    "rev",
    "position",
    "memberId",
    "memberName",
    "memberLogin",
    "meeting",
    "profile"
  ],
  "Meeting Question": [
    "rev",
    "position",
    "question",
    "meeting",
    "profile"
  ],
  "Meeting Inactive Member": [
    "rev",
    "position",
    "memberId",
    "meeting",
    "profile"
  ],
  "Meeting Reorder Item": [
    "rev",
    "position",
    "memberId",
    "meeting",
    "profile"
  ],
  "Text Value": [
    "rev",
    "position",
    "textKey",
    "textValue"
  ]
};
export const childKinds=["Team Member", "Template Question", "Profile Question", "Profile Inactive Member", "Meeting Participant", "Meeting Question", "Meeting Inactive Member", "Meeting Reorder Item", "Text Value"];

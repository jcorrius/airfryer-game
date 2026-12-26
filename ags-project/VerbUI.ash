// Classic 9-verb SCUMM-lite interface (480x270)
enum VerbId {
  eVerbGive = 0,
  eVerbOpen = 1,
  eVerbClose = 2,
  eVerbPickUp = 3,
  eVerbLookAt = 4,
  eVerbTalkTo = 5,
  eVerbUse = 6,
  eVerbPush = 7,
  eVerbPull = 8
};

import VerbId gCurrentVerb;
import InventoryItem* gPendingItem;
import bool gVerbBarEnabled;

import void SetVerbBarVisible(bool visible);
import void SelectVerb(VerbId v);
import void ClearPendingVerb();
import void UpdateVerbHighlight();
import void UpdateActionLine();
import void HandleInventoryItemClick(InventoryItem* item, MouseButton button);
import bool IsTwoStepVerb(VerbId v);
import String GetVerbTargetSentence(String targetName);
import void FallbackResponse();

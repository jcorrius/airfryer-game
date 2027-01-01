// Classic 9-verb SCUMM-lite interface (480x270)
enum VerbId {
  eVerbGoTo = 0,
  eVerbOpen = 1,
  eVerbClose = 2,
  eVerbPickUp = 3,
  eVerbLookAt = 4,
  eVerbTalkTo = 5,
  eVerbUse = 6,
  eVerbGive = 7,
  eVerbPull = 8
};

import VerbId gCurrentVerb;
import InventoryItem* gPendingItem;
import bool gVerbBarEnabled;
import bool gClearPendingNextTick;
import bool gRightClickLook;
import bool gFastDoorExit;
import int gPendingDoorWalkHs;

import void SetVerbBarVisible(bool visible);
import void SelectVerb(VerbId v);
import void ClearPendingVerb();
import void CancelPendingDoorWalk();
import void CancelPendingInvExamine();
import void FinishRightClickLook();
import void UpdateDoubleClickTimer();
import void UpdateDoorWalk();
import void UpdateVerbHighlight();
import void UpdateActionLine();
import void UpdateKeyboardCursor();
import void TriggerKeyboardClick(MouseButton button);
import void HandleInventoryItemClick(InventoryItem* item, MouseButton button);
import void HandleInventoryScreenClick(int sx, int sy, MouseButton button);
import void HandlePlayAreaClick(int sx, int sy, MouseButton button);
import void HandleGuiClickByIds(int guiId, int ctrlId);
import bool IsTwoStepVerb(VerbId v);
import String GetVerbTargetSentence(String targetName);
import void FallbackResponse();

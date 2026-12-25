#!/bin/bash
# Mutation check for claw_logic.h: each mutant changes one rule with sed; the host tests must fail for every one.
# Usage: host-tests/mutate.sh [workdir]   (default: ${TMPDIR:-/tmp}/claw-mut; nothing is written next to the sources)
# Each mutant runs under `timeout 60`: a mutant that freezes a state machine must not stall the whole run.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
SRC=$HERE/../claw_machine
W=${1:-${TMPDIR:-/tmp}/claw-mut}
mkdir -p "$W"

esc() { printf '%s' "$1" | sed -e 's/[]\/$*.^[]/\\&/g'; }
escr() { printf '%s' "$1" | sed -e 's/[\/&]/\\&/g'; }

killed=0
total=0
mut() {  # name, file (claw_logic.h or config.h), exact one-line text, replacement
  local name=$1 f=$2 a=$3 b=$4 n
  total=$((total + 1))
  n=$(grep -cF -- "$a" "$SRC/$f")
  if [ "$n" != 1 ]; then
    echo "$name: PATTERN FOUND $n TIMES (script error)"
    return
  fi
  cp "$SRC/claw_logic.h" "$SRC/config.h" "$W/"
  sed -e "s/$(esc "$a")/$(escr "$b")/" "$SRC/$f" > "$W/$f"
  if cmp -s "$SRC/$f" "$W/$f"; then
    echo "$name: NOT APPLIED (script error)"
    return
  fi
  if ! g++ -std=c++11 -O1 -I"$W" -o "$W/t" "$HERE/test_claw_logic.cpp" 2> "$W/cc.log"; then
    echo "$name: killed (does not compile)"
    killed=$((killed + 1))
    return
  fi
  local res last rc
  res=$(timeout 60 "$W/t" 2>&1)
  rc=$?
  last=$(printf '%s\n' "$res" | tail -1)
  if [ $rc -ne 0 ]; then
    [ $rc -eq 124 ] && last="timeout 60 s"
    echo "$name: killed ($last)"
    killed=$((killed + 1))
  else
    echo "$name: SURVIVED ($last)"
  fi
}
L=claw_logic.h
C=config.h

mut soft-limits-off $L 'ax[AX_X].lim = ax[AX_Y].lim = true;' 'ax[AX_X].lim = ax[AX_Y].lim = false;'
mut soft-limit-at-travel-end $C 'constexpr float X_MAX = X_END - SOFT_MARGIN;    //  93.5' 'constexpr float X_MAX = X_END;'
mut chute-rule-off $L 'inline float maxDepthAt(float xc, float yc) { return footOverChute(xc, yc) ? D_CHUTE : D_MAX; }' \
                      'inline float maxDepthAt(float xc, float yc) { return xc + yc > 1e9f ? D_CHUTE : D_MAX; }'
mut chute-edge-open $L 'return x0 <= CHUTE_X1 && x1 >= CHUTE_X0 && y0 <= CHUTE_Y1 && y1 >= CHUTE_Y0;' \
                       'return x0 < CHUTE_X1 && x1 > CHUTE_X0 && y0 < CHUTE_Y1 && y1 > CHUTE_Y0;'
mut chute-foot-narrow $C 'constexpr float FOOT_X0 = -60.0f, FOOT_X1 = 66.0f;   // CLAW_FOOT around the string' \
                         'constexpr float FOOT_X0 = -58.0f, FOOT_X1 = 66.0f;'
mut drop-depth-unclamped $L 'if (depth > mx) depth = mx;' 'if (false) depth = mx;'
mut low-claw-path-check-off $L 'if (ax[AX_W].pos > D_CHUTE + 0.05f && pathOverChute(x0, y0, tx, ty)) {' 'if (false) {'
mut home-order-x-first $L 'static constexpr uint8_t HOME_ORDER[3] = {AX_W, AX_X, AX_Y};' \
                          'static constexpr uint8_t HOME_ORDER[3] = {AX_X, AX_W, AX_Y};'
mut home-travel-limit-doubled $L '} else if (hRef_ - A.pos > travel) {' '} else if (hRef_ - A.pos > travel * 2) {'
mut home-no-stuck-backoff $L 'A.moveTo(A.pos + HOME_STUCK_BACKOFF, fast);' 'A.moveTo(A.pos + 0.5f, fast);'
mut home-no-slow-approach $L 'A.velocity(-slow);' 'A.velocity(-fast);'
mut unexpected-x-ignored $L 'if (swPressed(AX_X) && ax[AX_X].pos > X_HOME + UNEXP_MARGIN) fault(F_UNEXPECTED_SWITCH);' \
                            'if (false) fault(F_UNEXPECTED_SWITCH);'
mut z-lost-ignored $L 'fault(F_Z_LOST);  // lift reached d = -5 without the switch' 'enter(ST_CARRY, now);'
mut lift-no-rezero $L 'ax[AX_W].pos = 0;  // lift: depth re-zeroed at the switch' 'ax[AX_W].pos = ax[AX_W].pos;'
mut fresh-board-auto-homes $L 'if (elapsed(now, stateT0_, BOOT_DELAY_MS) && !settingsDefaulted) startHoming(now);' \
                              'if (elapsed(now, stateT0_, BOOT_DELAY_MS)) startHoming(now);'
mut console-move-no-timeout $L 'setDeadline(now_, t1 > t2 ? t1 : t2);' 'deadlineOn_ = false;'
mut state-timeout-off $L 'if (deadlineOn_ && reached(now, deadline_)) {' 'if (false) {'
mut cycle-cap-ignored $L 'uint32_t cycleCapMs() const { return (uint32_t)set[S_PLAY_TIME] * 1000UL + CYCLE_EXTRA_MS; }' \
                         'uint32_t cycleCapMs() const { return 0xFFFFFFF0UL; }'
mut fault-drivers-stay-on $L 'enable(false);' 'enable(true);'
mut fault-servo-stays-attached $L 'servoOn_ = false;' 'servoOn_ = true;'
mut servo-attach-before-write $L 'h.servoWrite(us);' ';'
mut safe-boot-no-closed-pulse $L 'h.servoWrite(closedUs);' 'h.servoWrite(1500);  h.servoWrite(closedUs + 1);'
mut claw-rate-limit-off $L 'float step = set[S_CLAW_DEG_S] * dt;' 'float step = 1000.0f;'
mut grip-hold-half $L 'if (sub_ == 1 && elapsed(now, subT_, (uint32_t)set[S_GRIP_HOLD])) {' \
                      'if (sub_ == 1 && elapsed(now, subT_, (uint32_t)set[S_GRIP_HOLD] / 2)) {'
mut carry-at-grip-angle $L 'alphaTarget_ = set[S_CARRY_ALPHA];' 'alphaTarget_ = set[S_GRIP_ALPHA];'
mut beam-glitch-counts $L 'if (in.beamMaxUs >= BEAM_BREAK_US) {' 'if (in.beamMaxUs > 0) {'
mut beam-window-long $L 'if (elapsed(now, relT0_, CHECK_WINDOW_MS)) {' 'if (elapsed(now, relT0_, CHECK_WINDOW_MS + 100)) {'
mut beam-not-watched-in-release $L 'if (beamEvent_) won_ = true;  // beam watched from the start of RELEASE' ';'
mut lost-command-stop-off $L 'elapsed(now, lastCmd_, (uint32_t)set[S_CMD_TIMEOUT])) {  // lost-command stop' \
                             'elapsed(now, lastCmd_, 600000UL)) {'
mut idle-off-winch-too $L 'en_[AX_X] = en_[AX_Y] = false;  // the winch stays enabled (spec 4, risk R5)' \
                          'en_[AX_X] = en_[AX_Y] = en_[AX_W] = false;'
mut credits-ignored $L 'if (set.flag(S_CREDITS_MODE) && credits_ == 0) {' 'if (false) {'
mut settings-crc-ignored $L 'if (b[0] != SET_VERSION || crc16(b, 1 + 4 * S_COUNT) != c) {' 'if (b[0] != SET_VERSION) {'
mut settings-range-off $L 'if (!(v >= SETDEFS[id].lo && v <= SETDEFS[id].hi)) return false;  // also rejects NaN' \
                          'if (false) return false;'
mut mech-settings-while-running $L 'if (state_ == ST_FAULT || state_ == ST_BOOT) return true;' 'return true;'
mut debounce-off $L 'if (r != stable && elapsed(now, since, ms)) {' 'if (r != stable) {'
mut isr-guard-off $L 'if (guard && (np < lo || np > hi)) {' 'if (false) {'
mut dir-no-lead-tick $L 'return STEP_DIR;' ';'
mut millis-wrap-unsafe $L 'inline bool elapsed(uint32_t now, uint32_t since, uint32_t ms) { return (uint32_t)(now - since) >= ms; }' \
                          'inline bool elapsed(uint32_t now, uint32_t since, uint32_t ms) { return now >= since + ms; }'
mut play-at-max-speed $L 'ax[AX_X].velocity(jx_ * sp);' 'ax[AX_X].velocity(jx_ * XY_VMAX);'
mut console-move-unclamped $L 'float tx = clampf(a1, X_MIN, X_MAX), ty = clampf(a2, Y_MIN, Y_MAX);' 'float tx = a1, ty = a2;'
mut planner-no-accel-limit $L 'float dv = want - v, mx = acc * dt;' 'float dv = want - v, mx = 1e9f;'

echo "$killed/$total mutants killed"
[ "$killed" = "$total" ]

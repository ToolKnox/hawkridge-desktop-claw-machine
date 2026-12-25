# Host unit tests for the desktop claw machine firmware logic. Native g++, no board.
# make -C firmware/host-tests              (build output in ./build unless BUILD=<dir> is given)
BUILD ?= build
CXX ?= g++
CXXFLAGS ?= -std=c++11 -Wall -Wextra -Werror -O1 -I../claw_machine

all: $(BUILD)/test_claw_logic
	$(BUILD)/test_claw_logic

$(BUILD)/test_claw_logic: test_claw_logic.cpp ../claw_machine/claw_logic.h ../claw_machine/config.h
	mkdir -p $(BUILD)
	$(CXX) $(CXXFLAGS) -o $@ test_claw_logic.cpp

clean:
	rm -f $(BUILD)/test_claw_logic

.PHONY: all clean

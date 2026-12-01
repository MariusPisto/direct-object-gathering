WS := $(abspath $(CURDIR)/../..)

install:
	@test "$(notdir $(abspath $(CURDIR)/..))" = src || (echo "Clone this repo inside <workspace>/src/ first" && false)
	sudo apt install -y python3-vcstool python3-colcon-common-extensions python3-rosdep
	vcs import $(WS)/src < deps.repos
	rosdep update
	rosdep install --from-paths $(WS)/src --ignore-src -y --rosdistro humble
	$(MAKE) build

build:
	cd $(WS) && colcon build

.PHONY: install build

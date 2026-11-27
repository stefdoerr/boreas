######################################
#
# boreas
#
######################################

# Buildroot recipe for mod-plugin-builder and the MOD Cloud Builder
# (builder.mod.audio/buildroot). Upload this file as is: the builder takes the
# bundle name from the file name. `make release` bumps the tag below.

BOREAS_VERSION = v0.2.0
BOREAS_SITE = https://github.com/stefdoerr/boreas.git
BOREAS_SITE_METHOD = git
BOREAS_GIT_SUBMODULES = y
BOREAS_BUNDLES = boreas.lv2

# needed for submodules support (dpf)
BOREAS_PRE_DOWNLOAD_HOOKS += MOD_PLUGIN_BUILDER_DOWNLOAD_WITH_SUBMODULES

BOREAS_TARGET_MAKE = $(TARGET_MAKE_ENV) $(TARGET_CONFIGURE_OPTS) $(MAKE) -C $(@D) PLUGIN_FORMATS=lv2

define BOREAS_BUILD_CMDS
	$(BOREAS_TARGET_MAKE)
endef

define BOREAS_INSTALL_TARGET_CMDS
	install -d $(TARGET_DIR)/usr/lib/lv2
	cp -rL $(@D)/bin/boreas.lv2 $(TARGET_DIR)/usr/lib/lv2/
endef

$(eval $(generic-package))

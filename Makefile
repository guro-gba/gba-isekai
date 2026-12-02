#---------------------------------------------------------------------------------------------------------------------
# Isekai Chronicle - Butano project Makefile.
#
# Processed graphics live in graphics/ and are generated from the free source art in assets_src/ by
# tools/gen_assets.py (run "make assets", needs Python 3 + Pillow). They are committed, so a normal build only needs
# Butano's usual requirements.
#---------------------------------------------------------------------------------------------------------------------
TARGET      	:=  isekai-chronicle
BUILD       	:=  build
LIBBUTANO   	:=  butano/butano
PYTHON      	:=  python3
SOURCES     	:=  src
INCLUDES    	:=  include
DATA        	:=
GRAPHICS    	:=  graphics
AUDIO       	:=  audio
AUDIOBACKEND	:=  null
AUDIOTOOL		:=
DMGAUDIO    	:=  dmg_audio
DMGAUDIOBACKEND	:=  default
ROMTITLE    	:=  ISEKAICHRON
ROMCODE     	:=  ISKC
USERFLAGS   	:=  -DBN_CFG_SPRITES_MAX_SORT_LAYERS=128
USERCXXFLAGS	:=
USERASFLAGS 	:=
USERLDFLAGS 	:=
USERLIBDIRS 	:=
USERLIBS    	:=
DEFAULTLIBS 	:=
STACKTRACE		:=
USERBUILD   	:=
EXTTOOL     	:=

ifndef LIBBUTANOABS
	export LIBBUTANOABS	:=	$(realpath $(LIBBUTANO))
endif

include $(LIBBUTANOABS)/butano.mak

.PHONY: assets
assets:
	$(PYTHON) -B tools/gen_assets.py

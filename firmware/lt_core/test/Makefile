OPENSSL ?= $(shell brew --prefix openssl@3 2>/dev/null || echo /usr)
SECP = ../../third_party/secp256k1
CFLAGS += -std=c11 -Wall -Wextra -Werror -O2 -I$(OPENSSL)/include
LDFLAGS += -L$(OPENSSL)/lib -lcrypto
# same libsecp256k1 configuration as the firmware (zephcore CMake)
SECP_DEFS = -DENABLE_MODULE_ECDH=1 -DENABLE_MODULE_EXTRAKEYS=1 -DENABLE_MODULE_SCHNORRSIG=1 \
            -DECMULT_WINDOW_SIZE=8 -DCOMB_BLOCKS=11 -DCOMB_TEETH=6
SECP_SRC = $(SECP)/src/secp256k1.c $(SECP)/src/precomputed_ecmult.c $(SECP)/src/precomputed_ecmult_gen.c

all: host_test nostr_test region_test qm_test link_test bridge_test tag_test

cmd_order_vectors.h: gen_cmd_order.py ../../../docs/vectors/command-order-v1.json
	python3 gen_cmd_order.py

host_test: host_test.c openssl_hooks.c ../lt_core.c ../lt_core.h lt2_vectors.h cmd_order_vectors.h
	$(CC) $(CFLAGS) -o $@ host_test.c openssl_hooks.c ../lt_core.c $(LDFLAGS) -lm

secp256k1.o: $(SECP_SRC)
	$(CC) -O2 -w $(SECP_DEFS) -I$(SECP)/include -c $(SECP)/src/secp256k1.c -o secp_main.o
	$(CC) -O2 -w $(SECP_DEFS) -I$(SECP)/include -c $(SECP)/src/precomputed_ecmult.c -o secp_pre.o
	$(CC) -O2 -w $(SECP_DEFS) -I$(SECP)/include -c $(SECP)/src/precomputed_ecmult_gen.c -o secp_pre_gen.o
	ld -r secp_main.o secp_pre.o secp_pre_gen.o -o $@

nostr_test: nostr_test.c openssl_hooks.c ../lt_nostr.c ../lt_nostr.h ../lt_core.c ../lt_secp_libsecp256k1.c nostr_vectors.h mailbox_vectors.h secp256k1.o
	$(CC) $(CFLAGS) -I$(SECP)/include -lm -o $@ nostr_test.c openssl_hooks.c ../lt_nostr.c ../lt_core.c \
	    ../lt_secp_libsecp256k1.c secp256k1.o $(LDFLAGS)

region_test: region_test.c openssl_hooks.c ../lt_region.c ../lt_region.h ../lt_country_grid.c ../lt_subregion_grid.c ../lt_core.c
	$(CC) $(CFLAGS) -o $@ region_test.c openssl_hooks.c ../lt_region.c ../lt_country_grid.c ../lt_subregion_grid.c ../lt_core.c $(LDFLAGS) -lm

qm_vectors.h: gen_qm_vectors.py quiet-mesh-v1.json
	python3 gen_qm_vectors.py

qm_test: qm_test.c openssl_hooks.c ../lt_core.c ../lt_core.h ../lt_region.c ../lt_country_grid.c ../lt_subregion_grid.c qm_vectors.h
	$(CC) $(CFLAGS) -o $@ qm_test.c openssl_hooks.c ../lt_core.c ../lt_region.c ../lt_country_grid.c ../lt_subregion_grid.c $(LDFLAGS) -lm

link_test: link_test.c openssl_hooks.c ../lt_core.c ../lt_link.c ../lt_core.h
	$(CC) $(CFLAGS) -o $@ link_test.c openssl_hooks.c ../lt_core.c ../lt_link.c $(LDFLAGS) -lm

tag_test: tag_test.c ../lt_tag_rules.h
	$(CC) $(CFLAGS) -o $@ tag_test.c

# functions cut out of ZephCore's main_tracker.cpp; skipped without the ZephCore checkout
tracker_sim:
	OPENSSL=$(OPENSSL) python3 tracker_sim.py

bridge_test: bridge_test.c lt2_vectors.h lock_vectors.h cmd_round_vectors.h openssl_hooks.c ../lt_bridge_core.c ../lt_bridge_core.h ../lt_road.c ../lt_road.h ../lt_nostr.c ../lt_core.c ../lt_region.c ../lt_country_grid.c ../lt_subregion_grid.c ../lt_secp_libsecp256k1.c secp256k1.o
	$(CC) $(CFLAGS) -I$(SECP)/include -o $@ bridge_test.c openssl_hooks.c ../lt_bridge_core.c ../lt_road.c ../lt_nostr.c ../lt_core.c \
	    ../lt_region.c ../lt_country_grid.c ../lt_subregion_grid.c ../lt_secp_libsecp256k1.c secp256k1.o $(LDFLAGS) -lm

test: all
	./host_test
	./qm_test
	./link_test
	./nostr_test
	./region_test
	./bridge_test
	./tag_test
	$(MAKE) tracker_sim

clean:
	rm -f host_test nostr_test region_test qm_test link_test bridge_test tag_test *.o

.PHONY: all test clean tracker_sim

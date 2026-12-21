CC ?= gcc
CFLAGS ?= -O3 -fPIC -fopenmp -Wall

../app/hpc/libtextclean.so: textclean.c
	$(CC) $(CFLAGS) -shared -o $@ $<

clean:
	rm -f ../app/hpc/libtextclean.so

LATEX ?= latex
PDFLATEX ?= pdflatex
LATEXFLAGS ?= -interaction=nonstopmode -halt-on-error -file-line-error

.PHONY: all dvi pdf clean
.DELETE_ON_ERROR:

all: dvi pdf

dvi: the-main-event.dvi

pdf: build/the-main-event.pdf

the-main-event.dvi: the-main-event.tex Makefile | build/dvi
	$(LATEX) $(LATEXFLAGS) -output-directory=build/dvi the-main-event.tex
	$(LATEX) $(LATEXFLAGS) -output-directory=build/dvi the-main-event.tex
	cp build/dvi/the-main-event.dvi $@

build/the-main-event.pdf: the-main-event.tex Makefile | build
	$(PDFLATEX) $(LATEXFLAGS) -output-directory=build the-main-event.tex
	$(PDFLATEX) $(LATEXFLAGS) -output-directory=build the-main-event.tex

build build/dvi:
	mkdir -p $@

clean:
	rm -f the-main-event.dvi \
	  build/the-main-event.aux build/the-main-event.log \
	  build/the-main-event.out build/the-main-event.pdf \
	  build/dvi/the-main-event.aux build/dvi/the-main-event.log \
	  build/dvi/the-main-event.out build/dvi/the-main-event.dvi

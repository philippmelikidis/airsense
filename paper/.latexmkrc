$pdf_mode    = 1;
$bibtex_use  = 2;          # call biber/bibtex even if .bib not under cwd
$biber       = 'biber --validate-datamodel %O %S';
$clean_ext   = 'bbl run.xml bcf nav snm vrb synctex.gz';

# Force biber as biblatex backend (auto-detect via .bcf works in modern latexmk,
# but we set it explicitly for older toolchains).
add_cus_dep('bcf', 'bbl', 0, 'biber_run');
sub biber_run {
    return system("biber --validate-datamodel \"$_[0]\"");
}

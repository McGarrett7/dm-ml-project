# Gom các file phụ (aux, log, toc, bbl, fls, fdb_latexmk...) vào thư mục build/
# PDF (và synctex) vẫn nằm cạnh DoAn.tex
$aux_dir = 'build';
$out_dir = '.';

# bibtex chạy trong build/ nên cần chỉ cho nó thư mục chứa file .bib
use Cwd;
my $src_dir = getcwd();
$bibtex = "bibtex -include-directory=\"$src_dir\" %O %S";

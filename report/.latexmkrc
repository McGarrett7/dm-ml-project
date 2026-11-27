# Gom các file phụ khi biên dịch (aux, log, toc, bbl, fls, fdb_latexmk, synctex...) vào thư mục build/.
# Chỉ DoAn.pdf nằm cạnh DoAn.tex.
$aux_dir = 'build';
$out_dir = '.';

# bibtex chạy trong build/ nên cần chỉ cho nó thư mục chứa file .bib (cú pháp -include-directory của MiKTeX)
use Cwd;
my $src_dir = getcwd();
$bibtex = "bibtex -include-directory=\"$src_dir\" %O %S";

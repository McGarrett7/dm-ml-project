# Phòng trường hợp biên dịch riêng một file chương (subfiles):
# mọi file sinh ra (kể cả PDF của chương) vào report/build/chuong/, không nằm lẫn trong Chuong/.
$aux_dir = '../build/chuong';
$out_dir = '../build/chuong';

# file .bib nằm ở report/, cần chỉ cho bibtex (cú pháp -include-directory của MiKTeX)
use Cwd;
my $bib_dir = Cwd::abs_path('..');
$bibtex = "bibtex -include-directory=\"$bib_dir\" %O %S";

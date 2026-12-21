# fecha.sh id nome-do-arquivo: junta imagem e som e confere o arquivo pronto
i=$1; o=saida4/$2-depoimento-v4.mp4
ffmpeg -v error -y -i tmp2/$i-mudo.mp4 -i tmp2/$i.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k -ar 48000 -movflags +faststart $o
echo "== $o"; ffprobe -v error -show_entries stream=codec_name,width,height,r_frame_rate,nb_frames,duration -of csv=p=0 $o; ls -la $o | awk '{print $5/1e6" MB"}'
ffmpeg -hide_banner -threads 4 -i $o -vf "scale=270:-1,freezedetect=n=0.0006:d=0.35,blackdetect=d=0.1:pix_th=0.06" -af ebur128=peak=true:framelog=quiet -f null - 2>&1 | grep -E "freeze_(start|duration)|black_start|    I:|Peak:|Error|error" 

document.addEventListener("DOMContentLoaded", () => {
  const btn = document.getElementById("send");
  const img = document.querySelector(".vlesu");
  const sound = document.getElementById("clickSound");

  btn.addEventListener("click", () => {
    // change img
    img.src = "./scaryface.jpeg";

    //turn on sound
    sound.currentTime = 0; //pressable few times
    sound.play();
  });
});

import random
import json
import time
import sys
from typing import Optional, Dict, Union, Tuple
import pygame

# Ініціалізація
pygame.init()
pygame.font.init()
pygame.mixer.init()

# --- Налаштування ---
WIDTH: int = 1000
HEIGHT: int = 600
GOAL_WIDTH: int = 200
PADDLE_WIDTH: int = 20
PADDLE_HEIGHT: int = 100
HOCKEY_PUCK_RADIUS: int = 15
WHITE: Tuple[int] = (255, 255, 255)
RED: Tuple[int] = (255, 0, 0)
BLUE: Tuple[int] = (0, 0, 255)
FPS: int = 60
MATCH_TIME: int = 9 * 60
AI_SPEEDS: Dict[str, int] = {"easy": 3, "medium": 5, "hard": 7}

# --- Звуки ---
try:
    GOAL_SOUND: Optional[pygame.mixer.Sound] = pygame.mixer.Sound("sounds/goal.wav")
    HIT_SOUND: Optional[pygame.mixer.Sound] = pygame.mixer.Sound("sounds/hit.wav")
    BONUS_SOUND: Optional[pygame.mixer.Sound] = pygame.mixer.Sound("sounds/bonus.wav")
except pygame.error:
    GOAL_SOUND = HIT_SOUND = BONUS_SOUND = None

window = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("🕹️ Аерохокей Ultimate Edition")
font = pygame.font.SysFont('Arial', 30)

mode: str = "menu"
difficulty: str = "medium"
score: list[int] = [0, 0]
timer: int = MATCH_TIME
start_time: Optional[float] = None
bonus_active: Optional[str] = None
bonus_timer: int = 0


class AirHockeyBat:
    """
    Клас, що представляє аерохокейну біту гравця або AI.
    """

    def __init__(self, x: int, color: Tuple[int, int, int], is_ai: bool = False) -> None:
        """
        Ініціалізує аерохокейну біту.

        :param x: Початкова координата по X.
        :param color: Колір аерохокейної біти (RGB).
        :param is_ai: Чи керує аерохокейною бітою AI.
        """
        self.rect = pygame.Rect(x, HEIGHT // 2 - PADDLE_HEIGHT // 2, PADDLE_WIDTH, PADDLE_HEIGHT)
        self.color = color
        self.speed = 6
        self.is_ai = is_ai

    def draw(self) -> None:
        """Малює аерохокейну біту на екрані."""
        pygame.draw.rect(window, self.color, self.rect)

    def move(self, up: bool = True) -> None:
        """
        Рухає аерохокейну біту вгору або вниз.

        :param up: Якщо True, рух вгору, інакше вниз.
        """
        if up:
            self.rect.y -= self.speed
        else:
            self.rect.y += self.speed
        self.rect.clamp_ip(pygame.Rect(0, 0, WIDTH, HEIGHT))

    def ai_move(self, hochey_puck: 'HockeyPuck') -> None:
        """
        Рух аерохокейну біту AI, щоб стежити за шайбою.

        :param hochey_puck: Об'єкт шайби.
        """
        if hochey_puck.rect.centery < self.rect.centery:
            self.rect.y -= self.speed
        elif hochey_puck.rect.centery > self.rect.centery:
            self.rect.y += self.speed
        self.rect.clamp_ip(pygame.Rect(0, 0, WIDTH, HEIGHT))


class HockeyPuck:
    """
    Клас, що представляє шайбу гри.
    """

    def __init__(self) -> None:
        """
        Ініціалізує шайбу з випадковою початковою швидкістю.
        """
        self.initial_vx = random.choice([-6, 6])
        self.initial_vy = random.choice([-4, 4])
        self.vx = self.initial_vx
        self.vy = self.initial_vy
        self.rect = pygame.Rect(0, 0, HOCKEY_PUCK_RADIUS * 2, HOCKEY_PUCK_RADIUS * 2)
        self.rect.center = (WIDTH // 2, HEIGHT // 2)

    def move(self) -> None:
        """
        Оновлює положення шайби і змінює напрямок при зіткненні зі стінками.
        """
        self.rect.x += self.vx
        self.rect.y += self.vy
        if self.rect.top <= 0 or self.rect.bottom >= HEIGHT:
            self.vy = -self.vy
            if HIT_SOUND:
                HIT_SOUND.play()

    def draw(self) -> None:
        """Малює шайбу на екрані."""
        pygame.draw.ellipse(window, WHITE, self.rect)

    def reset(self) -> None:
        """Скидає положення і швидкість шайби."""
        self.__init__()

    def restore_speed(self) -> None:
        """
        Відновлює початкову швидкість шайби (після бонусів).
        """
        self.vx = self.initial_vx if self.vx > 0 else -self.initial_vx
        self.vy = self.initial_vy if self.vy > 0 else -self.initial_vy


class Bonus:
    """
    Клас, що представляє бонуси на полі.
    """

    def __init__(self) -> None:
        """
        Ініціалізує бонус на випадковій позиції та з випадковим типом.
        """
        self.rect = pygame.Rect(random.randint(200, WIDTH - 200), random.randint(50, HEIGHT - 50), 30, 30)
        self.type = random.choice(["speed", "slow_ai", "invisible"])
        self.active = True

    def draw(self) -> None:
        """Малює бонус на екрані, якщо він активний."""
        if self.active:
            pygame.draw.rect(window, (255, 255, 0), self.rect)


def save_stats(result: str, category: str) -> None:
    """
    Зберігає статистику гри до JSON-файлу.

    :param result: Результат гри (наприклад, "Player 1", "AI", "Draw").
    :param category: Категорія режиму (наприклад, "pvp", "ai", "tournament").
    """
    stats_file = "stats.json"
    try:
        with open(stats_file, "r", encoding="utf-8") as f:
            stats: Dict[str, Dict[str, int]] = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        stats = {}

    if category not in stats:
        stats[category] = {}

    if result not in stats[category]:
        stats[category][result] = 0

    stats[category][result] += 1

    with open(stats_file, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=4)


def load_stats() -> Dict[str, Dict[str, int]]:
    """
    Завантажує статистику з JSON-файлу.

    :return: Словник зі статистикою.
    """
    stats_file = "stats.json"
    try:
        with open(stats_file, "r", encoding="utf-8") as f:
            stats = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        stats = {}
    return stats


def show_stats() -> None:
    """
    Відображає екран зі статистикою та чекає натиснення Esc або Backspace для виходу.
    """
    stats = load_stats()

    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.KEYDOWN:
                if event.key in [pygame.K_ESCAPE, pygame.K_BACKSPACE]:
                    return

        window.fill((0, 0, 0))
        y_offset = 100
        window.blit(font.render("Статистика:", True, WHITE), (WIDTH // 2 - 100, y_offset))
        y_offset += 40

        if not stats:
            window.blit(font.render("Немає даних", True, WHITE), (WIDTH // 2 - 80, y_offset))
        else:
            for mode, mode_stats in stats.items():
                window.blit(font.render(f"Режим: {mode}", True, (100, 200, 255)), (WIDTH // 2 - 100, y_offset))
                y_offset += 30
                for key, value in mode_stats.items():
                    text = f"{key}: {value}"
                    window.blit(font.render(text, True, WHITE), (WIDTH // 2 - 80, y_offset))
                    y_offset += 30
                y_offset += 20

        window.blit(font.render("Натисніть Esc або Backspace, щоб повернутись", True, WHITE),
                    (WIDTH // 2 - 250, HEIGHT - 50))
        pygame.display.update()


def game_loop(is_ai: bool = False, ai_difficulty: str = "medium") -> Union[str, list[int]]:
    """
    Основний цикл гри.

    :param is_ai: Якщо True, друга аерохокейна біта керується AI.
    :param ai_difficulty: Складність AI ("easy", "medium", "hard").
    :return: Результат матчу - список з рахунком [score_player1, score_player2]
             або рядок "quit", якщо гравець вийшов.
    """
    global score, timer, start_time, bonus_active, bonus_timer

    score = [0, 0]
    start_time = time.time()
    player1 = AirHockeyBat(50, RED)
    player2 = AirHockeyBat(WIDTH - 70, BLUE, is_ai)
    player2.speed = AI_SPEEDS.get(ai_difficulty, 5)
    ball = HockeyPuck()
    bonus = Bonus()
    invisible = False

    clock = pygame.time.Clock()
    running = True

    while running:
        clock.tick(FPS)
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return "quit"

        window.fill((0, 0, 0))

        timer = max(0, MATCH_TIME - int(time.time() - start_time))
        if timer == 0 or score[0] == 9 or score[1] == 9:
            break

        keys = pygame.key.get_pressed()
        if keys[pygame.K_w]:
            player1.move(True)
        if keys[pygame.K_s]:
            player1.move(False)
        if not is_ai:
            if keys[pygame.K_UP]:
                player2.move(True)
            if keys[pygame.K_DOWN]:
                player2.move(False)
        else:
            player2.ai_move(ball)

        ball.move()

        if ball.rect.colliderect(player1.rect) or ball.rect.colliderect(player2.rect):
            ball.vx = -ball.vx
            if HIT_SOUND:
                HIT_SOUND.play()

        if ball.rect.left <= 0:
            if HEIGHT // 2 - GOAL_WIDTH // 2 < ball.rect.centery < HEIGHT // 2 + GOAL_WIDTH // 2:
                score[1] += 1
                if GOAL_SOUND:
                    GOAL_SOUND.play()
                ball.reset()
            else:
                ball.vx = -ball.vx
                if HIT_SOUND:
                    HIT_SOUND.play()

        elif ball.rect.right >= WIDTH:
            if HEIGHT // 2 - GOAL_WIDTH // 2 < ball.rect.centery < HEIGHT // 2 + GOAL_WIDTH // 2:
                score[0] += 1
                if GOAL_SOUND:
                    GOAL_SOUND.play()
                ball.reset()
            else:
                ball.vx = -ball.vx
                if HIT_SOUND:
                    HIT_SOUND.play()

        if bonus.active and ball.rect.colliderect(bonus.rect):
            bonus_active = bonus.type
            bonus.active = False
            bonus_timer = pygame.time.get_ticks()
            if BONUS_SOUND:
                BONUS_SOUND.play()
            if bonus_active == "speed":
                ball.vx *= 1.5
                ball.vy *= 1.5
            elif bonus_active == "slow_ai":
                player2.speed = 2
            elif bonus_active == "invisible":
                invisible = True

        if bonus_active and pygame.time.get_ticks() - bonus_timer > 4000:
            bonus_active = None
            ball.restore_speed()
            player2.speed = AI_SPEEDS[ai_difficulty]
            invisible = False

        player1.draw()
        player2.draw()
        if not invisible:
            ball.draw()
        else:
            s = pygame.Surface((HOCKEY_PUCK_RADIUS * 2, HOCKEY_PUCK_RADIUS * 2), pygame.SRCALPHA)
            s.fill((255, 255, 255, 80))
            window.blit(s, ball.rect.topleft)

        bonus.draw()

        pygame.draw.rect(window, WHITE, (WIDTH // 2 - 1, 0, 2, HEIGHT))
        pygame.draw.rect(window, WHITE, (0, HEIGHT // 2 - GOAL_WIDTH // 2, 10, GOAL_WIDTH))
        pygame.draw.rect(window, WHITE, (WIDTH - 10, HEIGHT // 2 - GOAL_WIDTH // 2, 10, GOAL_WIDTH))

        window.blit(font.render(f"{score[0]} : {score[1]}", True, WHITE), (WIDTH // 2 - 30, 20))
        window.blit(font.render(f"Time: {timer}s", True, WHITE), (20, 20))

        pygame.display.update()

    return score


def main_menu() -> None:
    """
    Відображає головне меню та обробляє вибір користувача.
    """
    global mode, difficulty
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1:
                    result = game_loop(False)
                    if result == "quit":
                        return
                    winner = get_winner(result, is_ai=False)
                    save_stats(winner, "pvp")
                elif event.key == pygame.K_2:
                    select_difficulty()
                    result = game_loop(True, difficulty)
                    if result == "quit":
                        return
                    winner = get_winner(result, is_ai=True)
                    save_stats(winner, "ai")
                elif event.key == pygame.K_3:
                    run_tournament()
                elif event.key == pygame.K_4:
                    show_stats()

        window.fill((30, 30, 30))
        window.blit(font.render("Виберіть режим:", True, WHITE), (WIDTH // 2 - 100, 100))
        window.blit(font.render("1. PvP (1 на 1)", True, WHITE), (WIDTH // 2 - 100, 200))
        window.blit(font.render("2. Проти AI", True, WHITE), (WIDTH // 2 - 100, 250))
        window.blit(font.render("3. Турнір", True, WHITE), (WIDTH // 2 - 100, 300))
        window.blit(font.render("4. Статистика", True, WHITE), (WIDTH // 2 - 100, 350))
        pygame.display.update()


def select_difficulty() -> None:
    """
    Екран вибору складності для гри проти AI.
    """
    global difficulty
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1:
                    difficulty = "easy"
                    return
                elif event.key == pygame.K_2:
                    difficulty = "medium"
                    return
                elif event.key == pygame.K_3:
                    difficulty = "hard"
                    return

        window.fill((0, 0, 0))
        window.blit(font.render("Оберіть складність:", True, WHITE), (WIDTH // 2 - 150, 150))
        window.blit(font.render("1. easy", True, WHITE), (WIDTH // 2 - 100, 200))
        window.blit(font.render("2. medium", True, WHITE), (WIDTH // 2 - 100, 240))
        window.blit(font.render("3. hard", True, WHITE), (WIDTH // 2 - 100, 280))
        pygame.display.update()


def run_tournament() -> None:
    """
    Запускає серію матчів у турнірному режимі.
    Перший, хто виграє 3 матчі, або 3 нічиї, завершує турнір.
    """
    wins: list[int] = [0, 0]
    draws: int = 0
    match_number: int = 0

    while True:
        match_number += 1
        score = game_loop(True, "hard")
        if score == "quit":
            return
        if score[0] > score[1]:
            wins[0] += 1
        elif score[1] > score[0]:
            wins[1] += 1
        else:
            draws += 1
        if wins[0] == 3 or wins[1] == 3 or draws >= 3:
            break

    window.fill((0, 0, 0))
    if draws >= 3:
        result_text = "Турнір завершено! Гравець 1 виграв (за кількістю нічиїх)"
        save_stats("Player 1", "tournament")
    elif wins[0] > wins[1]:
        result_text = "Турнір завершено! Переможець: Гравець 1"
        save_stats("Player 1", "tournament")
    elif wins[1] > wins[0]:
        result_text = "Турнір завершено! Переможець: AI"
        save_stats("AI", "tournament")
    else:
        result_text = "Турнір завершено! Нічия у серії!"
        save_stats("Draw", "tournament")

    window.blit(font.render(result_text, True, WHITE), (WIDTH // 2 - 250, HEIGHT // 2 - 50))
    window.blit(font.render(f"Гравець 1: {wins[0]}  |  AI: {wins[1]}  |  Нічиї: {draws}", True, WHITE),
                (WIDTH // 2 - 250, HEIGHT // 2))
    window.blit(font.render(f"Зіграно матчів: {match_number}", True, WHITE), (WIDTH // 2 - 250, HEIGHT // 2 + 40))
    window.blit(font.render("Натисніть якусь клавішу, щоб повернутись", True, WHITE),
                (WIDTH // 2 - 250, HEIGHT // 2 + 80))
    pygame.display.update()

    waiting = True
    while waiting:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return
            elif event.type == pygame.KEYDOWN:
                waiting = False
    return


def get_winner(score: list[int], is_ai: bool = False) -> str:
    """
    Визначає переможця за рахунком.

    :param score: Список з двома елементами - рахунок обох гравців.
    :param is_ai: Чи другий гравець - AI.
    :return: Рядок з ім'ям переможця або "Draw" у випадку нічиєї.
    """
    if score[0] > score[1]:
        return "Player 1"
    elif score[1] > score[0]:
        return "AI" if is_ai else "Player 2"
    else:
        return "Draw"


if __name__ == "__main__":
    main_menu()
    pygame.quit()
    sys.exit()

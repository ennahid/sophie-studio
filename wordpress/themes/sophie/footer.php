<?php if (!defined('ABSPATH')) { exit; } ?>
</main>
<footer class="site-footer">
  <div class="wrap footer-grid">
    <div class="footer-brand">
      <a href="<?php echo esc_url(home_url('/')); ?>" aria-label="<?php echo esc_attr(get_bloginfo('name')); ?>, home">
        <picture>
          <source srcset="<?php echo esc_url(SOPHIE_THEME_URI . '/assets/img/wordmark.webp'); ?>" type="image/webp">
          <img src="<?php echo esc_url(SOPHIE_THEME_URI . '/assets/img/wordmark.png'); ?>" width="369" height="160" alt="<?php echo esc_attr(get_bloginfo('name')); ?>" loading="lazy" data-pin-nopin="true">
        </picture>
      </a>
      <p><?php echo esc_html(get_bloginfo('description') ?: 'Warm homes, thoughtful gifts, and seasonal decor.'); ?></p>
    </div>
    <nav class="footer-col" aria-label="Topics">
      <h2 class="footer-h">Explore</h2>
      <ul class="menu">
        <?php foreach (get_categories(['hide_empty' => true]) as $c) {
            if ($c->slug === 'uncategorized') { continue; }
            printf('<li><a href="%s">%s</a></li>', esc_url(get_category_link($c)), esc_html($c->name));
        } ?>
      </ul>
    </nav>
    <nav class="footer-col" aria-label="Site">
      <h2 class="footer-h">Sophie Studio</h2>
      <?php wp_nav_menu(['theme_location' => 'footer', 'container' => false, 'fallback_cb' => 'sophie_footer_fallback', 'depth' => 1]); ?>
    </nav>
  </div>
  <div class="wrap footer-legal">
    <p>&copy; <?php echo esc_html(wp_date('Y')); ?> <?php bloginfo('name'); ?>. As an Amazon Associate we earn from qualifying purchases.</p>
  </div>
</footer>
<?php wp_footer(); ?>
</body>
</html>

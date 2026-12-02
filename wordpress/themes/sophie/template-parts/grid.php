<?php
/** The main loop as a card grid. */
if (!defined('ABSPATH')) { exit; }
if (have_posts()) : ?>
  <div class="grid grid-3">
    <?php $i = 0; while (have_posts()) : the_post();
      get_template_part('template-parts/card', null, ['excerpt' => true, 'eager' => $i++ < 3]);
    endwhile; ?>
  </div>
  <?php sophie_pagination();
else : ?>
  <div class="empty">
    <img src="<?php echo esc_url(SOPHIE_THEME_URI . '/assets/img/bow.png'); ?>" width="120" height="97" alt="" data-pin-nopin="true">
    <p>Nothing here yet. New ideas are on the way.</p>
    <?php get_search_form(); ?>
  </div>
<?php endif;

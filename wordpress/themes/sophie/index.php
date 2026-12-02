<?php if (!defined('ABSPATH')) { exit; } get_header(); ?>
<div class="wrap section">
  <header class="page-head">
    <p class="eyebrow">The journal</p>
    <h1 class="page-title"><?php echo is_home() ? 'Latest ideas' : wp_kses_post(get_the_archive_title()); ?></h1>
  </header>
  <?php get_template_part('template-parts/grid'); ?>
</div>
<?php get_footer();

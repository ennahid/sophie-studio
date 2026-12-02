<?php if (!defined('ABSPATH')) { exit; } get_header(); ?>
<div class="wrap section">
  <header class="page-head">
    <?php sophie_breadcrumbs(); ?>
    <p class="eyebrow"><?php echo is_category() ? 'Category' : (is_tag() ? 'Topic' : 'Archive'); ?></p>
    <h1 class="page-title"><?php echo esc_html(is_category() || is_tag() ? single_term_title('', false) : wp_strip_all_tags(get_the_archive_title())); ?></h1>
    <?php if ($desc = get_the_archive_description()) : ?><div class="page-desc"><?php echo wp_kses_post($desc); ?></div><?php endif; ?>
  </header>
  <?php get_template_part('template-parts/grid'); ?>
</div>
<?php get_footer();
